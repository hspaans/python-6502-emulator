"""Tests for 6502 relative branch instructions."""

import pytest

from m6502 import Memory, Processor


BRANCHES = [
    (0x90, "flag_c", False),  # BCC
    (0xB0, "flag_c", True),  # BCS
    (0xF0, "flag_z", True),  # BEQ
    (0x30, "flag_n", True),  # BMI
    (0xD0, "flag_z", False),  # BNE
    (0x10, "flag_n", False),  # BPL
    (0x50, "flag_v", False),  # BVC
    (0x70, "flag_v", True),  # BVS
]


@pytest.mark.parametrize(("opcode", "flag", "taken_value"), BRANCHES)
@pytest.mark.parametrize("offset", [0x7F, 0x80])
def test_branch_taken(
    opcode: int, flag: str, taken_value: bool, offset: int
) -> None:
    """A taken branch adds the signed offset and costs one extra cycle."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.program_counter = 0x0200
    setattr(cpu, flag, taken_value)
    memory[0x0200] = opcode
    memory[0x0201] = offset

    cpu.execute(1)

    signed_offset = offset if offset < 0x80 else offset - 0x100
    expected = (0x0202 + signed_offset) & 0xFFFF
    assert cpu.program_counter == expected
    assert cpu.cycles == (4 if (0x0202 & 0xFF00) != (expected & 0xFF00) else 3)
    assert getattr(cpu, flag) is taken_value


@pytest.mark.parametrize(("opcode", "flag", "taken_value"), BRANCHES)
def test_branch_not_taken(opcode: int, flag: str, taken_value: bool) -> None:
    """A branch that is not taken only consumes its opcode and operand."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    setattr(cpu, flag, not taken_value)
    memory[cpu.program_counter] = opcode
    memory[cpu.program_counter + 1] = 0x7F

    cpu.execute(1)

    assert cpu.program_counter == Processor.PC_INIT + 2
    assert cpu.cycles == 2
    assert getattr(cpu, flag) is (not taken_value)


def test_branch_wraps_program_counter() -> None:
    """Relative branch targets wrap at the 16-bit address limit."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.program_counter = 0xFFFD
    cpu.flag_z = True
    memory[0xFFFD] = 0xF0
    memory[0xFFFE] = 0x01

    cpu.execute(1)

    assert cpu.program_counter == 0x0000
    assert cpu.cycles == 4
