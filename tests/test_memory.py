"""Verifies that the memory class works as expected."""

import pytest

from m6502 import Memory


@pytest.mark.parametrize("size", [0x0200, 0xFFFF, 0x10000])
def test_init_memory_size(size: int) -> None:
    """
    Verify with invalid memory sizes.

    TODO: Verify correct memory sizes

    :param size: The size of the memory
    :return: None
    """
    memory = Memory(size)  # noqa: E302 F841 PLW0612
    assert len(memory.memory) == size


def test_init_memory_none_size() -> None:
    """Verify that a None size initializes the full address space."""
    memory = Memory(None)
    assert len(memory.memory) == 0x10000


@pytest.mark.parametrize("size", [0x01FF, 0x10001])
def test_init_memory_valueerror(size: int) -> None:
    """
    Verify with invalid memory sizes.

    TODO: Verify correct memory sizes

    :param size: The size of the memory
    :return: None
    """
    with pytest.raises(ValueError, match="Memory size is not valid"):
        memory = Memory(size)  # noqa: E302 F841 PLW612


@pytest.mark.parametrize("i", range(0x0000, 0x0100))
def test_write_zero_page(i: int) -> None:
    """
    Verify that the Zero Page memory can be written to and read from.

    :param i: The address to write to
    :return: None
    """
    memory = Memory()
    memory[i] = 0xA5
    assert memory[i] == 0xA5


@pytest.mark.parametrize("i", range(0x0100, 0x0200))
def test_write_stack(i: int) -> None:
    """
    Verify that the Stack memory can be written to and read from.

    :param i: The address to write to
    :return: None
    """
    memory = Memory()
    memory[i] = 0xA5
    assert memory[i] == 0xA5


@pytest.mark.parametrize("i", [0xFFFC, 0xFFFD])
def test_write_vector(i: int) -> None:
    """
    Verify that the C64 vector memory can be written to and read from.

    :param i: The address to write to
    :return: None
    """
    memory = Memory()
    memory[i] = 0xA5
    assert memory[i] == 0xA5


@pytest.mark.parametrize("address", [-1, 0x10000, 1.5])
def test_read_invalid_address(address: int | float) -> None:
    """Verify that invalid addresses cannot be read."""
    memory = Memory()
    with pytest.raises(ValueError, match="Memory address is not valid"):
        _ = memory[address]


@pytest.mark.parametrize("address", [-1, 0x10000, 1.5])
def test_write_invalid_address(address: int | float) -> None:
    """Verify that invalid addresses cannot be written."""
    memory = Memory()
    with pytest.raises(ValueError, match="Memory address is not valid"):
        memory[address] = 0xA5


@pytest.mark.parametrize("value", [-1, 0x100, 1.5])
def test_write_invalid_value(value: int | float) -> None:
    """Verify that only byte values can be written."""
    memory = Memory()
    with pytest.raises(ValueError, match="Value is not a valid byte"):
        memory[0] = value


def test_write_last_address() -> None:
    """Verify that the last address in the default memory is usable."""
    memory = Memory()
    memory[0xFFFF] = 0xA5
    assert memory[0xFFFF] == 0xA5
