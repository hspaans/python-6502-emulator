"""Tests for AND, EOR, ORA, and BIT instructions."""

import pytest

from m6502 import Memory, Processor


@pytest.mark.parametrize(
    ("opcode", "addressing", "cycles", "result"),
    [
        (0x29, "imm", 2, 0x45),
        (0x25, "zp", 3, 0x45),
        (0x35, "zpx", 4, 0x45),
        (0x2D, "abs", 4, 0x45),
        (0x3D, "abx", 4, 0x45),
        (0x39, "aby", 4, 0x45),
        (0x21, "inx", 6, 0x45),
        (0x31, "iny", 5, 0x45),
    ],
)
def test_and_addressing_modes(
    opcode: int, addressing: str, cycles: int, result: int
) -> None:
    """Verify AND across immediate, zero-page, absolute, and indirect modes."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0xC5
    cpu.reg_x = 0x02
    cpu.reg_y = 0x03
    memory[Processor.PC_INIT] = opcode

    if addressing == "imm":
        memory[Processor.PC_INIT + 1] = 0x45
    elif addressing == "zp":
        memory[Processor.PC_INIT + 1] = 0x80
        memory[0x80] = 0x45
    elif addressing == "zpx":
        memory[Processor.PC_INIT + 1] = 0x80
        memory[0x82] = 0x45
    elif addressing == "abs":
        memory[Processor.PC_INIT + 1] = 0x00
        memory[Processor.PC_INIT + 2] = 0x02
        memory[0x0200] = 0x45
    elif addressing in ("abx", "aby"):
        memory[Processor.PC_INIT + 1] = 0x00
        memory[Processor.PC_INIT + 2] = 0x02
        memory[0x0202 if addressing == "abx" else 0x0203] = 0x45
    elif addressing == "inx":
        memory[Processor.PC_INIT + 1] = 0x80
        memory[0x82] = 0x00
        memory[0x83] = 0x02
        memory[0x0200] = 0x45
    else:
        memory[Processor.PC_INIT + 1] = 0x80
        memory[0x80] = 0xFD
        memory[0x81] = 0x02
        memory[0x0300] = 0x45

    cpu.execute(cycles)

    assert cpu.reg_a == result
    assert cpu.flag_z is False
    assert cpu.flag_n is False


@pytest.mark.parametrize(
    ("opcode", "operand", "result"),
    [(0x49, 0x45, 0x80), (0x45, 0xFF, 0x3A), (0x4D, 0x80, 0x45)],
)
def test_eor_addressing_examples(opcode: int, operand: int, result: int) -> None:
    """Verify EOR updates the accumulator and N/Z flags."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0xC5
    memory[Processor.PC_INIT] = opcode

    if opcode == 0x49:
        memory[Processor.PC_INIT + 1] = operand
        cpu.execute(2)
    elif opcode == 0x45:
        memory[Processor.PC_INIT + 1] = 0x80
        memory[0x80] = operand
        cpu.execute(3)
    else:
        memory[Processor.PC_INIT + 1] = 0x00
        memory[Processor.PC_INIT + 2] = 0x02
        memory[0x0200] = operand
        cpu.execute(4)

    assert cpu.reg_a == result
    assert cpu.flag_n is bool(result & 0x80)
    assert cpu.flag_z is (result == 0)


@pytest.mark.parametrize(
    ("opcode", "operand", "result"),
    [(0x09, 0x02, 0xC7), (0x05, 0x38, 0xFD), (0x0D, 0x80, 0xC5)],
)
def test_ora_addressing_examples(opcode: int, operand: int, result: int) -> None:
    """Verify ORA updates the accumulator and N/Z flags."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0xC5
    memory[Processor.PC_INIT] = opcode

    if opcode == 0x09:
        memory[Processor.PC_INIT + 1] = operand
        cpu.execute(2)
    elif opcode == 0x05:
        memory[Processor.PC_INIT + 1] = 0x80
        memory[0x80] = operand
        cpu.execute(3)
    else:
        memory[Processor.PC_INIT + 1] = 0x00
        memory[Processor.PC_INIT + 2] = 0x02
        memory[0x0200] = operand
        cpu.execute(4)

    assert cpu.reg_a == result
    assert cpu.flag_n is bool(result & 0x80)
    assert cpu.flag_z is (result == 0)


@pytest.mark.parametrize(
    ("opcode", "address_byte", "cycles", "value", "flag_z", "flag_n", "flag_v"),
    [
        (0x24, 0x80, 3, 0x00, True, False, False),
        (0x24, 0x80, 3, 0xC0, True, True, True),
        (0x24, 0x80, 3, 0x01, False, False, False),
        (0x2C, None, 4, 0x40, True, False, True),
        (0x2C, None, 4, 0xC1, False, True, True),
    ],
)
def test_bit(
    opcode: int,
    address_byte: int | None,
    cycles: int,
    value: int,
    flag_z: bool,
    flag_n: bool,
    flag_v: bool,
) -> None:
    """Verify BIT sets Z from the accumulator and N/V from memory."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0x0F
    memory[Processor.PC_INIT] = opcode

    if opcode == 0x24:
        memory[Processor.PC_INIT + 1] = address_byte
        memory[address_byte] = value
    else:
        memory[Processor.PC_INIT + 1] = 0x00
        memory[Processor.PC_INIT + 2] = 0x02
        memory[0x0200] = value

    cpu.execute(cycles)

    assert cpu.flag_z is flag_z
    assert cpu.flag_n is flag_n
    assert cpu.flag_v is flag_v
