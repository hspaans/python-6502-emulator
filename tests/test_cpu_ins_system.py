"""Tests for 6502 system instructions."""

from m6502 import Memory, Processor


def test_brk_pushes_state_and_uses_interrupt_vector() -> None:
    """BRK pushes a padding-adjusted return address and status."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.flag_c = True
    cpu.flag_z = False
    cpu.flag_i = False
    cpu.flag_d = True
    cpu.flag_v = False
    cpu.flag_n = True
    memory[Processor.PC_INIT] = 0x00
    memory[Processor.PC_INIT + 1] = 0xEA
    memory[0xFFFE] = 0x34
    memory[0xFFFF] = 0x12

    cpu.execute(7)

    return_address = Processor.PC_INIT + 2
    assert (cpu.program_counter, cpu.stack_pointer, cpu.cycles) == (
        0x1234,
        Processor.SP_INIT - 3,
        7,
    )
    assert (
        memory[Processor.SP_INIT],
        memory[Processor.SP_INIT - 1],
        memory[Processor.SP_INIT - 2],
    ) == (
        return_address >> 8,
        return_address & 0xFF,
        0xB9,
    )
    assert cpu.flag_i is True


def test_rti_restores_status_and_program_counter() -> None:
    """RTI restores status followed by the exact stacked return address."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.stack_pointer = 0x01FA
    cpu.flag_b = False
    memory[Processor.PC_INIT] = 0x40
    memory[0x01FB] = 0xC5
    memory[0x01FC] = 0x34
    memory[0x01FD] = 0x12

    cpu.execute(6)

    assert (cpu.program_counter, cpu.stack_pointer, cpu.cycles) == (
        0x1234,
        Processor.SP_INIT,
        6,
    )
    assert (
        cpu.flag_n,
        cpu.flag_v,
        cpu.flag_d,
        cpu.flag_i,
        cpu.flag_z,
        cpu.flag_c,
    ) == (True, True, False, True, False, True)
    assert cpu.flag_b is False
