"""Tests for arithmetic and comparison instructions."""

import pytest

from m6502 import Memory, Processor

ACCUMULATOR_MODES = [
    (0x69, "imm", 2),
    (0x65, "zp", 3),
    (0x75, "zpx", 4),
    (0x6D, "abs", 4),
    (0x7D, "abx", 5),
    (0x79, "aby", 5),
    (0x61, "inx", 6),
    (0x71, "iny", 6),
]

SBC_MODES = [
    (0xE9, "imm", 2),
    (0xE5, "zp", 3),
    (0xF5, "zpx", 4),
    (0xED, "abs", 4),
    (0xFD, "abx", 5),
    (0xF9, "aby", 5),
    (0xE1, "inx", 6),
    (0xF1, "iny", 6),
]

CMP_MODES = [
    (0xC9, "imm", 2),
    (0xC5, "zp", 3),
    (0xD5, "zpx", 4),
    (0xCD, "abs", 4),
    (0xDD, "abx", 5),
    (0xD9, "aby", 5),
    (0xC1, "inx", 6),
    (0xD1, "iny", 6),
]


def load_operand(
    memory: Memory, cpu: Processor, opcode: int, addressing: str, operand: int
) -> int:
    """Load an instruction and its operand into memory."""
    memory[Processor.PC_INIT] = opcode
    if addressing == "imm":
        memory[Processor.PC_INIT + 1] = operand
        return Processor.PC_INIT + 2
    if addressing in ("zp", "zpx"):
        memory[Processor.PC_INIT + 1] = 0x80
        address = 0x80 + (cpu.reg_x if addressing == "zpx" else 0)
        memory[address & 0xFF] = operand
        return Processor.PC_INIT + 2
    if addressing == "abs":
        memory[Processor.PC_INIT + 1] = 0x00
        memory[Processor.PC_INIT + 2] = 0x02
        memory[0x0200] = operand
        return Processor.PC_INIT + 3
    if addressing in ("abx", "aby"):
        memory[Processor.PC_INIT + 1] = 0xFF
        memory[Processor.PC_INIT + 2] = 0x02
        offset = cpu.reg_x if addressing == "abx" else cpu.reg_y
        memory[0x02FF + offset] = operand
        return Processor.PC_INIT + 3
    if addressing == "inx":
        memory[Processor.PC_INIT + 1] = 0x80
        pointer = (0x80 + cpu.reg_x) & 0xFF
        memory[pointer] = 0x00
        memory[(pointer + 1) & 0xFF] = 0x03
        memory[0x0300] = operand
        return Processor.PC_INIT + 2

    memory[Processor.PC_INIT + 1] = 0x80
    memory[0x80] = 0xFF
    memory[0x81] = 0x02
    memory[0x02FF + cpu.reg_y] = operand
    return Processor.PC_INIT + 2


@pytest.mark.parametrize(
    ("opcode", "index", "operands", "data", "cycles"),
    [
        (0x7D, 1, (0x00, 0x02), {0x0201: 0x10}, 4),
        (0x79, 1, (0x00, 0x02), {0x0201: 0x10}, 4),
        (0x71, 1, (0x80,), {0x80: 0x00, 0x81: 0x02, 0x0201: 0x10}, 5),
        (0x75, 1, (0xFF,), {0x00: 0x10}, 4),
        (0x61, 0, (0xFF,), {0xFF: 0x00, 0x00: 0x03, 0x0300: 0x10}, 6),
        (0x61, 1, (0xFF,), {0x00: 0x00, 0x01: 0x03, 0x0300: 0x10}, 6),
        (0x71, 1, (0xFF,), {0xFF: 0x00, 0x00: 0x03, 0x0301: 0x10}, 5),
    ],
)
def test_arithmetic_operand_boundaries(
    opcode: int,
    index: int,
    operands: tuple[int, ...],
    data: dict[int, int],
    cycles: int,
) -> None:
    """Exercise shared arithmetic operand wrapping and no-crossing timing."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0x20
    cpu.reg_x = cpu.reg_y = index
    cpu.flag_c = False
    memory[Processor.PC_INIT] = opcode
    for offset, value in enumerate(operands, start=1):
        memory[Processor.PC_INIT + offset] = value
    for address, value in data.items():
        memory[address] = value

    cpu.execute(cycles)

    assert cpu.reg_a == 0x30
    assert cpu.program_counter == Processor.PC_INIT + 1 + len(operands)
    assert cpu.cycles == cycles


@pytest.mark.parametrize(("opcode", "addressing", "cycles"), ACCUMULATOR_MODES)
def test_adc_addressing_modes(opcode: int, addressing: str, cycles: int) -> None:
    """Verify ADC operands in every addressing mode."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0x20
    cpu.reg_x = cpu.reg_y = 1
    cpu.flag_c = False
    next_pc = load_operand(memory, cpu, opcode, addressing, 0x10)

    cpu.execute(cycles)

    assert (cpu.reg_a, cpu.program_counter, cpu.cycles) == (0x30, next_pc, cycles)
    assert (cpu.flag_c, cpu.flag_z, cpu.flag_n, cpu.flag_v) == (
        False,
        False,
        False,
        False,
    )


@pytest.mark.parametrize(("opcode", "addressing", "cycles"), SBC_MODES)
def test_sbc_addressing_modes(opcode: int, addressing: str, cycles: int) -> None:
    """Verify SBC operands in every addressing mode."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0x20
    cpu.reg_x = cpu.reg_y = 1
    cpu.flag_c = True
    next_pc = load_operand(memory, cpu, opcode, addressing, 0x10)

    cpu.execute(cycles)

    assert (
        cpu.reg_a,
        cpu.program_counter,
        cpu.cycles,
        cpu.flag_c,
        cpu.flag_z,
        cpu.flag_n,
        cpu.flag_v,
    ) == (
        0x10,
        next_pc,
        cycles,
        True,
        False,
        False,
        False,
    )


@pytest.mark.parametrize(("opcode", "addressing", "cycles"), CMP_MODES)
def test_cmp_addressing_modes(opcode: int, addressing: str, cycles: int) -> None:
    """Verify CMP operands in every addressing mode without changing A."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = 0x20
    cpu.reg_x = cpu.reg_y = 1
    next_pc = load_operand(memory, cpu, opcode, addressing, 0x10)

    cpu.execute(cycles)

    assert (cpu.reg_a, cpu.program_counter, cpu.cycles) == (0x20, next_pc, cycles)
    assert (cpu.flag_c, cpu.flag_z, cpu.flag_n) == (True, False, False)


@pytest.mark.parametrize(
    ("opcode", "addressing", "cycles"),
    [
        (0xE0, "imm", 2),
        (0xE4, "zp", 3),
        (0xEC, "abs", 4),
        (0xC0, "imm", 2),
        (0xC4, "zp", 3),
        (0xCC, "abs", 4),
    ],
)
def test_cpx_cpy_addressing_modes(opcode: int, addressing: str, cycles: int) -> None:
    """Verify CPX and CPY across their addressing modes."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_x = cpu.reg_y = 0x20
    next_pc = load_operand(memory, cpu, opcode, addressing, 0x10)

    cpu.execute(cycles)

    assert (cpu.reg_x, cpu.reg_y) == (0x20, 0x20)
    assert (cpu.program_counter, cpu.cycles) == (next_pc, cycles)
    assert (cpu.flag_c, cpu.flag_z, cpu.flag_n) == (True, False, False)


@pytest.mark.parametrize(
    ("accumulator", "operand", "carry_in", "result", "carry", "overflow"),
    [
        (0x00, 0x00, False, 0x00, False, False),
        (0xFF, 0x01, False, 0x00, True, False),
        (0x7F, 0x01, False, 0x80, False, True),
        (0x80, 0x80, False, 0x00, True, True),
        (0x00, 0x00, True, 0x01, False, False),
    ],
)
def test_adc_flags(
    accumulator: int,
    operand: int,
    carry_in: bool,
    result: int,
    carry: bool,
    overflow: bool,
) -> None:
    """Verify ADC carry, overflow, zero, and negative flags."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = accumulator
    cpu.flag_c = carry_in
    load_operand(memory, cpu, 0x69, "imm", operand)

    cpu.execute(2)

    assert cpu.reg_a == result
    assert (cpu.flag_c, cpu.flag_v) == (carry, overflow)
    assert (cpu.flag_z, cpu.flag_n) == (result == 0, bool(result & 0x80))


@pytest.mark.parametrize(
    ("accumulator", "operand", "carry_in", "result", "carry", "overflow"),
    [
        (0x01, 0x01, True, 0x00, True, False),
        (0x00, 0x01, True, 0xFF, False, False),
        (0x80, 0x01, True, 0x7F, True, True),
        (0x7F, 0xFF, True, 0x80, False, True),
        (0x05, 0x02, False, 0x02, True, False),
    ],
)
def test_sbc_flags(
    accumulator: int,
    operand: int,
    carry_in: bool,
    result: int,
    carry: bool,
    overflow: bool,
) -> None:
    """Verify SBC carry, overflow, zero, and negative flags."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = accumulator
    cpu.flag_c = carry_in
    load_operand(memory, cpu, 0xE9, "imm", operand)

    cpu.execute(2)

    assert cpu.reg_a == result
    assert (cpu.flag_c, cpu.flag_v) == (carry, overflow)
    assert (cpu.flag_z, cpu.flag_n) == (result == 0, bool(result & 0x80))


@pytest.mark.parametrize(
    ("opcode", "register", "value", "carry", "zero", "negative"),
    [
        (0xC9, "a", 0x20, True, True, False),
        (0xC9, "a", 0x21, False, False, True),
        (0xE0, "x", 0x10, True, False, False),
        (0xE0, "x", 0x21, False, False, True),
        (0xC0, "y", 0x20, True, True, False),
    ],
)
def test_compare_flags(
    opcode: int,
    register: str,
    value: int,
    carry: bool,
    zero: bool,
    negative: bool,
) -> None:
    """Verify compare flags and overflow preservation."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = cpu.reg_x = cpu.reg_y = 0x20
    cpu.flag_v = True
    load_operand(memory, cpu, opcode, "imm", value)

    cpu.execute(2)

    assert (cpu.flag_c, cpu.flag_z, cpu.flag_n, cpu.flag_v) == (
        carry,
        zero,
        negative,
        True,
    )
    assert getattr(cpu, f"reg_{register}") == 0x20


@pytest.mark.parametrize(
    ("opcode", "accumulator", "operand", "carry_in", "result", "carry_out"),
    [
        (0x69, 0x09, 0x01, False, 0x10, False),
        (0x69, 0x99, 0x01, False, 0x00, True),
        (0xE9, 0x10, 0x01, True, 0x09, True),
        (0xE9, 0x00, 0x01, True, 0x99, False),
    ],
)
def test_decimal_arithmetic(
    opcode: int,
    accumulator: int,
    operand: int,
    carry_in: bool,
    result: int,
    carry_out: bool,
) -> None:
    """Verify packed BCD ADC and SBC results."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = accumulator
    cpu.flag_d = True
    cpu.flag_c = carry_in
    load_operand(memory, cpu, opcode, "imm", operand)

    cpu.execute(2)

    assert (cpu.reg_a, cpu.flag_c) == (result, carry_out)


@pytest.mark.parametrize(
    ("opcode", "accumulator", "operand", "carry_in", "negative", "zero", "overflow"),
    [
        (0x69, 0x99, 0x01, False, True, False, False),
        (0x69, 0x79, 0x00, True, True, False, True),
        (0x69, 0x00, 0x00, False, False, True, False),
        (0xE9, 0x10, 0x01, True, False, False, False),
        (0xE9, 0x00, 0x01, True, True, False, False),
        (0xE9, 0x80, 0x01, True, False, False, True),
        (0xE9, 0x00, 0x00, True, False, True, False),
        (0xE9, 0x00, 0x80, True, True, False, True),
    ],
)
def test_decimal_arithmetic_flags(
    opcode: int,
    accumulator: int,
    operand: int,
    carry_in: bool,
    negative: bool,
    zero: bool,
    overflow: bool,
) -> None:
    """Verify NMOS decimal flags independently of the adjusted accumulator."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = accumulator
    cpu.flag_d = True
    cpu.flag_c = carry_in
    cpu.flag_n = not negative
    cpu.flag_z = not zero
    cpu.flag_v = not overflow
    load_operand(memory, cpu, opcode, "imm", operand)

    cpu.execute(2)

    assert (cpu.flag_n, cpu.flag_z, cpu.flag_v) == (negative, zero, overflow)
