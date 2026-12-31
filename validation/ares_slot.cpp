// SPDX-License-Identifier: MPL-2.0

#include <ares/ares.hpp>
#include <ares/debug/debug.cpp>
#include <ares/node/node.cpp>
#include <component/processor/sh2/sh2.hpp>

#include <array>
#include <iostream>
#include <map>
#include <vector>

ares::Platform* ares::platform = nullptr;
nall::atomic<bool> ares::_runAhead = false;

struct Bus final : ares::SH2 {
  std::map<u32, u8> ram;
  std::vector<std::array<u32, 4>> accesses;

  auto instructionPrologue(u16) -> void override {}
  auto step(u32) -> void override {}

  auto read(u32 address, u32 width) -> u32 {
    u32 value = 0;
    for (u32 offset = 0; offset < width; ++offset) {
      auto byte = ram.find(address + offset);
      value = (value << 8) | (byte == ram.end() ? 0 : byte->second);
    }
    return value;
  }
  auto write(u32 address, u32 width, u32 value) -> void {
    accesses.push_back({address, width, value, 1});
    for (u32 offset = 0; offset < width; ++offset)
      ram[address + offset] = u8(value >> (8 * (width - offset - 1)));
  }

  auto busReadByte(u32 address) -> u32 override { return read(address, 1); }
  auto busReadWord(u32 address) -> u32 override { return read(address, 2); }
  auto busReadLong(u32 address) -> u32 override {
    u32 value = read(address, 4);
    accesses.push_back({address, 4, value, 0});
    return value;
  }
  auto busWriteByte(u32 address, u32 value) -> void override { write(address, 1, value); }
  auto busWriteWord(u32 address, u32 value) -> void override { write(address, 2, value); }
  auto busWriteLong(u32 address, u32 value) -> void override { write(address, 4, value); }
};

int main() {
  Bus cpu{};
  // The interpreter invalidates translated pages on writes in this build.
  cpu.recompiler.reset();
  u32 pc;
  while (std::cin >> pc) {
    cpu.ram.clear();
    cpu.accesses.clear();
    auto& regs = cpu.regs;
    regs = {};
    regs.PC = pc + 4;  // ares stores the architectural PC plus four.
    u32 sr, bytes;
    std::cin >> sr >> regs.PR >> regs.GBR >> regs.VBR >> regs.MACH >> regs.MACL;
    regs.SR = sr;
    regs.PPM = ares::SH2::Branch::Step;
    for (auto& reg : regs.R) std::cin >> reg;
    std::cin >> bytes;
    for (u32 index = 0; index < bytes; ++index) {
      u32 address, value;
      std::cin >> address >> value;
      cpu.ram[address] = u8(value);
    }

    cpu.execute(u16(cpu.busReadWord(regs.PC - 4)));
    cpu.instructionEpilogue();
    if (!cpu.inDelaySlot()) return 1;
    // Sample at exception entry, before executing the handler or applying
    // the interpreter's post-instruction PC update.
    cpu.execute(u16(cpu.busReadWord(regs.PC - 4)));
    if (cpu.inDelaySlot()) return 1;

    std::cout << "case " << regs.PC - 4 << ' ' << u32(regs.SR) << ' ' << regs.PR << ' '
              << regs.GBR << ' ' << regs.VBR << ' ' << regs.MACH << ' ' << regs.MACL;
    for (auto reg : regs.R) std::cout << ' ' << reg;
    std::cout << ' ' << cpu.accesses.size();
    for (const auto& operation : cpu.accesses)
      for (auto value : operation) std::cout << ' ' << value;
    std::cout << ' ' << cpu.ram.size();
    for (const auto& [address, value] : cpu.ram)
      std::cout << ' ' << address << ' ' << u32(value);
    std::cout << '\n';
  }
}
