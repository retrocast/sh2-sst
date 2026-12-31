// SPDX-License-Identifier: MPL-2.0

package sh2

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

type sstState struct {
	R                                [16]uint32
	PC, SR, PR, GBR, VBR, MACH, MACL uint32
	RAM                              [][2]uint32
}

type sstAccess struct {
	address, size, value uint32
	operation            string
}

type sstBus struct {
	*testBus
	code                map[uint32]bool
	accesses            []sstAccess
	rmwAddress          uint32
	rmwOpen, rmwInvalid bool
	rmwPairs            int
}

func (b *sstBus) SH2RMWRead(address uint32, now int64, slave bool) (uint8, uint32) {
	value, cycles := b.testBus.SH2RMWRead(address, now, slave)
	b.rmwInvalid = b.rmwInvalid || b.rmwOpen
	b.rmwOpen = true
	b.rmwAddress = address
	b.read(address, 1, uint32(value))
	return value, cycles
}

func (b *sstBus) SH2RMWWrite(address uint32, value uint8, now int64) uint32 {
	b.rmwInvalid = b.rmwInvalid || !b.rmwOpen || b.rmwAddress != address
	b.rmwOpen = false
	b.rmwPairs++
	b.accesses = append(b.accesses, sstAccess{address, 1, uint32(value), "write"})
	return b.testBus.SH2RMWWrite(address, value, now)
}

func (b *sstBus) read(address, size, value uint32) {
	if size != 2 || !b.code[address] {
		b.accesses = append(b.accesses, sstAccess{address, size, value, "read"})
	}
}

func (b *sstBus) Read32(address uint32) uint32 {
	value := b.testBus.Read32(address)
	b.read(address, 4, value)
	return value
}

func (b *sstBus) Write32(address, value uint32) {
	b.accesses = append(b.accesses, sstAccess{address, 4, value, "write"})
	b.testBus.Write32(address, value)
}

func (b *sstBus) SH2Read16(address uint32, now int64, slave bool) (uint16, uint32) {
	value, cycles := b.testBus.SH2Read16(address, now, slave)
	b.read(address, 2, uint32(value))
	return value, cycles
}

func (b *sstBus) SH2Read32(address uint32, now int64, slave bool) (uint32, uint32) {
	value, cycles := b.testBus.SH2Read32(address, now, slave)
	b.read(address, 4, value)
	return value, cycles
}

func (b *sstBus) SH2Write32(address, value uint32, now int64, slave bool) uint32 {
	b.accesses = append(b.accesses, sstAccess{address, 4, value, "write"})
	return b.testBus.SH2Write32(address, value, now, slave)
}

type sstVector struct {
	Name, Source    string
	Opcodes         []uint16
	Initial, Final  sstState
	Accesses        [][4]json.RawMessage
	CompareMasks    map[string]uint32 `json:"compare_masks"`
	IgnoreFinal     []string          `json:"ignore_final"`
	LockedRMW       bool              `json:"locked_rmw"`
	ExceptionVector int               `json:"exception_vector"`
	Fault           *struct {
		Address, Size uint32
		Operation     string
	}
	Interrupt *struct {
		Before int
		Level  uint8
		Vector uint16
	}
}

func TestRetrocastSH2SST(t *testing.T) {
	directory := os.Getenv("RETROCAST_SH2_SST")
	if directory == "" {
		t.Fatal("set RETROCAST_SH2_SST to the absolute path of the corpus v1 directory")
	}
	paths, err := filepath.Glob(filepath.Join(directory, "*.json"))
	if err != nil {
		t.Fatal(err)
	}
	count := 0
	for _, path := range paths {
		data, err := os.ReadFile(path)
		if err != nil {
			t.Fatal(err)
		}
		var vectors []sstVector
		if err := json.Unmarshal(data, &vectors); err != nil {
			t.Fatal(err)
		}
		for _, vector := range vectors {
			// ares separately replays slot-illegal exception entry. erings
			// defines vector 6 but does not dispatch it.
			if vector.Source == "hitachi-manual" && vector.ExceptionVector != 6 {
				count++
				t.Run(vector.Name, func(t *testing.T) { checkSSTVector(t, vector) })
			}
		}
	}
	if count == 0 {
		t.Fatal("no manual vectors found")
	}
	t.Logf("replayed %d manual vectors", count)
}

func checkSSTVector(t *testing.T, v sstVector) {
	bus := &sstBus{testBus: newTestBus(0x10000), code: map[uint32]bool{}}
	for i := range v.Opcodes {
		bus.code[v.Initial.PC+uint32(2*i)] = true
	}
	for _, byte := range v.Initial.RAM {
		bus.Write8(byte[0], uint8(byte[1]))
	}
	cpu := New(bus, true)
	cpu.reg = Registers{R: v.Initial.R, PC: v.Initial.PC, SR: v.Initial.SR,
		PR: v.Initial.PR, GBR: v.Initial.GBR, VBR: v.Initial.VBR,
		MACH: v.Initial.MACH, MACL: v.Initial.MACL}
	var executed []uint16
	accepted := 0
	cpu.TraceFunc = func(_ uint32, op uint16) {
		if op == 0xFFFF {
			accepted++
		} else {
			executed = append(executed, op)
		}
	}

	steps := len(v.Opcodes)
	acceptsIRQ := v.Interrupt != nil && uint32(v.Interrupt.Level) > (v.Initial.SR>>4)&15
	if acceptsIRQ && v.Interrupt.Before > 0 {
		steps++
	}
	for step := 0; step < steps; step++ {
		if v.Interrupt != nil && v.Interrupt.Before == step {
			cpu.SetIRL(v.Interrupt.Level, v.Interrupt.Vector)
		}
		if !cpu.Step() {
			t.Fatal("reference did not step")
		}
	}

	expectedOps := v.Opcodes
	expectedIRQs := 0
	if acceptsIRQ {
		expectedIRQs = 1
		if v.Interrupt.Before == 0 {
			expectedOps = nil
		}
	}
	if accepted != expectedIRQs {
		t.Errorf("accepted %d interrupts, want %d", accepted, expectedIRQs)
	}
	if !reflect.DeepEqual(executed, expectedOps) {
		t.Errorf("executed %04x, want %04x", executed, expectedOps)
	}
	if cpu.addrError != (v.Fault != nil) {
		t.Errorf("address error: got %t, want %t", cpu.addrError, v.Fault != nil)
	}
	if v.Fault != nil {
		opcode := v.Opcodes[0]
		var address uint32
		var operation string
		switch opcode & 0xF00F {
		case 0x6001, 0x6002:
			address = v.Initial.R[(opcode>>4)&15]
			operation = "read"
		case 0x2001, 0x2002:
			address = v.Initial.R[(opcode>>8)&15]
			operation = "write"
		default:
			t.Fatalf("unexpected faulting opcode %04x", opcode)
		}
		width := uint32(1) << (opcode & 15)
		if v.Fault.Address != address || v.Fault.Size != width || v.Fault.Operation != operation {
			t.Error("fault metadata does not match opcode and input registers")
		}
	}

	actual := cpu.Registers()
	want := Registers{R: v.Final.R, PC: v.Final.PC, SR: v.Final.SR,
		PR: v.Final.PR, GBR: v.Final.GBR, VBR: v.Final.VBR,
		MACH: v.Final.MACH, MACL: v.Final.MACL}
	if mask, ok := v.CompareMasks["mach"]; ok {
		actual.MACH &= mask
		want.MACH &= mask
	}
	for _, field := range v.IgnoreFinal {
		switch field {
		case "r1":
			want.R[1] = actual.R[1]
		case "r3":
			want.R[3] = actual.R[3]
		default:
			t.Fatalf("unsupported ignore field %s", field)
		}
	}
	if actual != want {
		t.Errorf("registers: got %+v, want %+v", actual, want)
	}

	expected := make([]sstAccess, 0, len(v.Accesses))
	for _, raw := range v.Accesses {
		var access sstAccess
		values := []any{&access.address, &access.size, &access.value, &access.operation}
		for i, value := range values {
			if err := json.Unmarshal(raw[i], value); err != nil {
				t.Fatal(err)
			}
		}
		expected = append(expected, access)
	}
	if len(bus.accesses) != len(expected) || len(expected) > 0 && !reflect.DeepEqual(bus.accesses, expected) {
		t.Errorf("data accesses: got %+v, want %+v", bus.accesses, expected)
	}
	if bus.rmwInvalid || bus.rmwOpen || bus.rmwPairs > 1 || (bus.rmwPairs == 1) != v.LockedRMW {
		t.Errorf("locked RMW: got %d completed pairs (open=%t, invalid=%t), want locked=%t",
			bus.rmwPairs, bus.rmwOpen, bus.rmwInvalid, v.LockedRMW)
	}
	for _, byte := range v.Final.RAM {
		if value := bus.Read8(byte[0]); value != uint8(byte[1]) {
			t.Errorf("RAM[%08x]: got %02x, want %02x", byte[0], value, byte[1])
		}
	}
}
