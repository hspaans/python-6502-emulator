"""Tests for 6502 jump and subroutine instructions."""

from m6502 import Memory, Processor


def test_jmp_absolute() -> None:
    """JMP absolute loads the destination and takes three cycles."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    flags = (
        cpu.flag_c,
        cpu.flag_z,
        cpu.flag_i,
        cpu.flag_d,
        cpu.flag_b,
        cpu.flag_v,
        cpu.flag_n,
    )
    memory[Processor.PC_INIT] = 0x4C
    memory[Processor.PC_INIT + 1] = 0x34
    memory[Processor.PC_INIT + 2] = 0x12

    cpu.execute(3)

    assert (cpu.program_counter, cpu.cycles) == (0x1234, 3)
    assert (
        cpu.flag_c,
        cpu.flag_z,
        cpu.flag_i,
        cpu.flag_d,
        cpu.flag_b,
        cpu.flag_v,
        cpu.flag_n,
    ) == flags


def test_jmp_indirect_wraps_pointer_page() -> None:
    """JMP indirect wraps a page-boundary high-byte read on the 6502."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    memory[Processor.PC_INIT] = 0x6C
    memory[Processor.PC_INIT + 1] = 0xFF
    memory[Processor.PC_INIT + 2] = 0x12
    memory[0x12FF] = 0x78
    memory[0x1200] = 0x56
    memory[0x1300] = 0x99

    cpu.execute(5)

    assert (cpu.program_counter, cpu.cycles) == (0x5678, 5)


def test_jsr_pushes_return_address_and_jumps() -> None:
    """JSR pushes the final operand address high-byte first."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    memory[Processor.PC_INIT] = 0x20
    memory[Processor.PC_INIT + 1] = 0x34
    memory[Processor.PC_INIT + 2] = 0x12

    cpu.execute(6)

    return_address = Processor.PC_INIT + 2
    assert (cpu.program_counter, cpu.stack_pointer, cpu.cycles) == (
        0x1234,
        Processor.SP_INIT - 2,
        6,
    )
    assert (memory[Processor.SP_INIT], memory[Processor.SP_INIT - 1]) == (
        return_address >> 8,
        return_address & 0xFF,
    )


def test_rts_pulls_return_address_and_advances() -> None:
    """RTS restores the return address and advances past the JSR operand."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.stack_pointer = 0x01FB
    memory[Processor.PC_INIT] = 0x60
    memory[0x01FC] = 0xE4
    memory[0x01FD] = 0xFC

    cpu.execute(6)

    assert (cpu.program_counter, cpu.stack_pointer, cpu.cycles) == (
        Processor.PC_INIT + 3,
        Processor.SP_INIT,
        6,
    )
