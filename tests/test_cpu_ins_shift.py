"""Tests for shift and rotate instructions."""

import pytest

from m6502 import Memory, Processor

SHIFT_MODES = [
    ("acc", 2),
    ("zp", 5),
    ("zpx", 6),
    ("abs", 6),
    ("abx", 7),
]

SHIFT_OPCODES = {
    "asl": (0x0A, 0x06, 0x16, 0x0E, 0x1E),
    "lsr": (0x4A, 0x46, 0x56, 0x4E, 0x5E),
    "rol": (0x2A, 0x26, 0x36, 0x2E, 0x3E),
    "ror": (0x6A, 0x66, 0x76, 0x6E, 0x7E),
}


def load_shift(
    memory: Memory,
    cpu: Processor,
    opcode: int,
    addressing: str,
    value: int,
) -> tuple[int, int | None]:
    """Load a shift instruction and return its next PC and target address."""
    memory[Processor.PC_INIT] = opcode
    if addressing == "acc":
        cpu.reg_a = value
        return Processor.PC_INIT + 1, None
    if addressing in ("zp", "zpx"):
        memory[Processor.PC_INIT + 1] = 0x80
        address = 0x80 + (cpu.reg_x if addressing == "zpx" else 0)
        memory[address] = value
        return Processor.PC_INIT + 2, address

    memory[Processor.PC_INIT + 1] = 0x00
    memory[Processor.PC_INIT + 2] = 0x02
    address = 0x0200 + (cpu.reg_x if addressing == "abx" else 0)
    memory[address] = value
    return Processor.PC_INIT + 3, address


@pytest.mark.parametrize(
    ("operation", "expected"),
    [("asl", 0x02), ("lsr", 0x40), ("rol", 0x03), ("ror", 0xC0)],
)
@pytest.mark.parametrize(
    ("addressing", "cycles"), SHIFT_MODES, ids=[mode[0] for mode in SHIFT_MODES]
)
def test_shift_addressing_modes(
    operation: str, expected: int, addressing: str, cycles: int
) -> None:
    """Verify every official mode writes the result with the correct timing."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_x = 1
    cpu.flag_c = True
    cpu.flag_v = True
    opcode = SHIFT_OPCODES[operation][
        [mode for mode, _cycles in SHIFT_MODES].index(addressing)
    ]
    next_pc, address = load_shift(memory, cpu, opcode, addressing, 0x81)

    cpu.execute(cycles)

    result = cpu.reg_a if address is None else memory[address]
    assert (result, cpu.program_counter, cpu.cycles) == (expected, next_pc, cycles)
    assert (cpu.flag_c, cpu.flag_z, cpu.flag_n) == (
        True,
        False,
        bool(expected & 0x80),
    )
    assert cpu.flag_v is True


@pytest.mark.parametrize(
    (
        "opcode",
        "value",
        "carry_in",
        "result",
        "carry_out",
        "negative",
        "zero",
    ),
    [
        (0x0A, 0x80, False, 0x00, True, False, True),
        (0x0A, 0x40, True, 0x80, False, True, False),
        (0x4A, 0x01, False, 0x00, True, False, True),
        (0x4A, 0x80, True, 0x40, False, False, False),
        (0x2A, 0x7F, True, 0xFF, False, True, False),
        (0x2A, 0x80, False, 0x00, True, False, True),
        (0x6A, 0x00, True, 0x80, False, True, False),
        (0x6A, 0x01, False, 0x00, True, False, True),
    ],
)
def test_shift_accumulator_flags(
    opcode: int,
    value: int,
    carry_in: bool,
    result: int,
    carry_out: bool,
    negative: bool,
    zero: bool,
) -> None:
    """Verify shifted-out bits, incoming carry, and N/Z boundary behavior."""
    memory = Memory()
    cpu = Processor(memory)
    cpu.reset()
    cpu.reg_a = value
    cpu.flag_c = carry_in
    cpu.flag_b = False
    cpu.flag_d = True
    cpu.flag_i = False
    cpu.flag_v = True
    memory[Processor.PC_INIT] = opcode

    cpu.execute(2)

    assert cpu.reg_a == result
    assert (cpu.flag_c, cpu.flag_n, cpu.flag_z) == (carry_out, negative, zero)
    assert (cpu.flag_b, cpu.flag_d, cpu.flag_i, cpu.flag_v) == (
        False,
        True,
        False,
        True,
    )
