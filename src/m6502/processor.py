"""Emulation of the MOT-6502 Processor."""

import sys

from . import Memory


class Processor:  # noqa: PLR904
    """
    MOT-6502 Processor.

    Memory Structure and Special Areas

    The 6502 utilizes a 16-bit address bus, allowing it to address 65536 bytes ($0000-$FFFF). This memory space is conceptually divided into 256 pages, each containing 256 memory locations.

    1. Zero Page ($0000-$00FF): This first page is particularly significant for 6502 addressing. Address modes that operate on the Zero Page are special because they only require an 8-bit operand to specify the address, compared to the 16-bit operand needed for addresses in other pages. This results in shorter instruction sizes (2 bytes vs. 3 bytes) and faster execution (typically one cycle quicker). The Zero Page is often used for variables and constants due to this speed advantage, making it behave somewhat like additional registers. The 65816, a later processor, uses direct addressing modes that add the contents of a direct register to a zeropage address instead of traditional zeropage modes.

    2. Stack ($0100-$01FF): The second page of memory is reserved for the processor stack and cannot be relocated. This is a 256-byte Last-In-First-Out (LIFO) stack, which grows downwards from $01FF towards $0100. The 8-bit Stack Pointer (SP) register holds the low byte (offset) of the current stack address, meaning the actual memory location is $0100 + SP. Pushing a byte stores the value at the current SP location ($0100,S) and then post-decrements the SP. Pulling increments the SP first, then retrieves the byte from the new location.

    3. General-Purpose ($0200-$FFFF): The remaining memory is used for various purposes, including RAM, ROM, and memory-mapped I/O devices. Jump vectors for interrupts and reset are located at the very top of this space, from $FFFA to $FFFF.

    Types of Address Modes

    The 6502 supports various address modes, allowing instructions to obtain their operands or target addresses in different ways. These modes are part of the instruction's opcode pattern and affect the instruction's size and execution time.

    Common address modes include:
      - Impliced
      - Immediate: The operand is a literal 8-bit value provided immediately
        after the opcode in memory. It is typically prefixed with # in assembly syntax. Example: LDA #nn

      - Absolute: The operand is a full 16-bit address pointing to any location
        in the 64KB memory space. Example: LDX nnnn

      - Absolute, X: The operand is a full 16-bit address pointing to any
        location in the 64KB memory space. Example: LDX nnnn,X

      - Absolute, Y:
      - Zero Page: The operand is an 8-bit address pointing to a location in the
        Zero Page ($0000-$00FF). This is faster and uses fewer bytes than
        absolute addressing. Example: LDA nnnn

      - Zero Page, X: LDA

      - Zero Page, Y:

      - Indexed Indirect
      - Indirect Indexed
    """

    PC_INIT = 0xFCE2  # Hardcoded start vector post-reset
    SP_INIT = 0x01FD  # Hardcoded stack pointer post-reset

    # fmt: off
    _ADDRESSING = [
        #  0  |  1   |  2   |  3   |  4   |  5   |  6   |  7   |  8   |  9   |  A   |  B   |  C   |  D   |  E   |  F   |
        "imp", "inx", "imp", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "acc", "imm", "abs", "abs", "abs", "abs",  # 0
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpx", "zpx", "imp", "aby", "imp", "aby", "abx", "abx", "abx", "abx",  # 1
        "abs", "inx", "imp", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "acc", "imm", "abs", "abs", "abs", "abs",  # 2
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpx", "zpx", "imp", "aby", "imp", "aby", "abx", "abx", "abx", "abx",  # 3
        "imp", "inx", "imp", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "acc", "imm", "abs", "abs", "abs", "abs",  # 4
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpx", "zpx", "imp", "aby", "imp", "aby", "abx", "abx", "abx", "abx",  # 5
        "imp", "inx", "imp", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "acc", "imm", "ind", "abs", "abs", "abs",  # 6
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpx", "zpx", "imp", "aby", "imp", "aby", "abx", "abx", "abx", "abx",  # 7
        "imm", "inx", "imm", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "imp", "imm", "abs", "abs", "abs", "abs",  # 8
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpy", "zpy", "imp", "aby", "imp", "aby", "abx", "abx", "aby", "aby",  # 9
        "imm", "inx", "imm", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "imp", "imm", "abs", "abs", "abs", "abs",  # A
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpy", "zpy", "imp", "aby", "imp", "aby", "abx", "abx", "aby", "aby",  # B
        "imm", "inx", "imm", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "imp", "imm", "abs", "abs", "abs", "abs",  # C
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpx", "zpx", "imp", "aby", "imp", "aby", "abx", "abx", "abx", "abx",  # D
        "imm", "inx", "imm", "inx", "zp",  "zp",  "zp",  "zp",  "imp", "imm", "imp", "imm", "abs", "abs", "abs", "abs",  # E
        "rel", "iny", "imp", "iny", "zpx", "zpx", "zpx", "zpx", "imp", "aby", "imp", "aby", "abx", "abx", "abx", "abx",  # F
    ]

    _OPCODES = [
        #  0  |  1   |  2   |  3   |  4   |  5   |  6   |  7   |  8   |  9   |  A   |  B   |  C   |  D   |  E   |  F   |
        "brk", "ora", "nop", "slo", "nop", "ora", "asl", "slo", "php", "ora", "asl", "nop", "nop", "ora", "asl", "slo",  # 0
        "bpl", "ora", "nop", "slo", "nop", "ora", "asl", "slo", "clc", "ora", "nop", "slo", "nop", "ora", "asl", "slo",  # 1
        "jsr", "and", "nop", "rla", "bit", "and", "rol", "rla", "plp", "and", "rol", "nop", "bit", "and", "rol", "rla",  # 2
        "bmi", "and", "nop", "rla", "nop", "and", "rol", "rla", "sec", "and", "nop", "rla", "nop", "and", "rol", "rla",  # 3
        "rti", "eor", "nop", "sre", "nop", "eor", "lsr", "sre", "pha", "eor", "lsr", "nop", "jmp", "eor", "lsr", "sre",  # 4
        "bvc", "eor", "nop", "sre", "nop", "eor", "lsr", "sre", "cli", "eor", "nop", "sre", "nop", "eor", "lsr", "sre",  # 5
        "rts", "adc", "nop", "rra", "nop", "adc", "ror", "rra", "pla", "adc", "ror", "nop", "jmp", "adc", "ror", "rra",  # 6
        "bvs", "adc", "nop", "rra", "nop", "adc", "ror", "rra", "sei", "adc", "nop", "rra", "nop", "adc", "ror", "rra",  # 7
        "nop", "sta", "nop", "sax", "sty", "sta", "stx", "sax", "dey", "nop", "txa", "nop", "sty", "sta", "stx", "sax",  # 8
        "bcc", "sta", "nop", "nop", "sty", "sta", "stx", "sax", "tya", "sta", "txs", "nop", "nop", "sta", "nop", "nop",  # 9
        "ldy", "lda", "ldx", "lax", "ldy", "lda", "ldx", "lax", "tay", "lda", "tax", "nop", "ldy", "lda", "ldx", "lax",  # A
        "bcs", "lda", "nop", "lax", "ldy", "lda", "ldx", "lax", "clv", "lda", "tsx", "lax", "ldy", "lda", "ldx", "lax",  # B
        "cpy", "cmp", "nop", "dcp", "cpy", "cmp", "dec", "dcp", "iny", "cmp", "dex", "nop", "cpy", "cmp", "dec", "dcp",  # C
        "bne", "cmp", "nop", "dcp", "nop", "cmp", "dec", "dcp", "cld", "cmp", "nop", "dcp", "nop", "cmp", "dec", "dcp",  # D
        "cpx", "sbc", "nop", "isb", "cpx", "sbc", "inc", "isb", "inx", "sbc", "nop", "sbc", "cpx", "sbc", "inc", "isb",  # E
        "beq", "sbc", "nop", "isb", "nop", "sbc", "inc", "isb", "sed", "sbc", "nop", "isb", "nop", "sbc", "inc", "isb",  # F
    ]

    def __init__(self, memory: Memory) -> None:
        """
        Initialize the processor.

        :param memory: The memory to use
        """
        self.memory = memory
        self.reg_a = 0  # Accumulator A
        self.reg_y = 0  # Index Register Y
        self.reg_x = 0  # Index Register X

        self.program_counter = 0  # Program Counter PC
        self.stack_pointer   = 0  # Stack Pointer S
        self.cycles          = 0  # Cycles used

        self.flag_c = True  # Status flag - Carry Flag
        self.flag_z = True  # Status flag - Zero Flag
        self.flag_i = True  # Status flag - Interrupt Disable
        self.flag_d = True  # Status flag - Decimal Mode Flag
        self.flag_b = True  # Status flag - Break Command
        self.flag_v = True  # Status flag - Overflow Flag
        self.flag_n = True  # Status flag - Negative Flag

    def reset(self) -> None:
        """Reset processor to initial state."""
        self.program_counter = self.PC_INIT  # Hardcoded start vector post-reset
        self.stack_pointer   = self.SP_INIT  # Hardcoded stack pointer post-reset
        self.cycles          = 0             # Set cycle count to zero
        self.flag_i          = True          # Set Interrupt Disable to True
        self.flag_d          = False         # Set Decimal Mode to False
        self.flag_b          = True          # Set Break Command to True
    # fmt: on

    def _fetch_byte(self) -> int:
        """
        Fetch a byte from memory[program-counter].

        Fetch a byte from memory at the location of the program_counter and
        increase the program_counter by one (1).

        :return: Returns the byte read from memory.
        :rtype: int
        """
        data = self._read_byte(self.program_counter)
        self.program_counter += 1
        return data

    def _fetch_word(self) -> int:
        """
        Fetch a word from memory[program-counter].

        Fetch a word, two (2) bytes, from memory at the location of the
        program_counter and increase the program_counter by two (2).

        :return: int
        """
        data = self._read_word(self.program_counter)
        self.program_counter += 2
        return data

    def _read_byte(self, address: int) -> int:
        """
        Read a byte from memory[address].

        Read a byte from memory at the given address. As the bus is being
        accessed at the cost of one (1) cycle per byte read.

        :param address: The memory address to read from.
        :return: int
        """
        data = self.memory[address]
        self.cycles += 1
        return data

    def _read_word(self, address: int) -> int:
        """
        Read a word from memory[address].

        Read a word, two bytes, from memory starting at the given address. The
        read_byte() method is being used to read the memory after which the
        order of the low and high byte is applied.

        :param address: The memory address to read from.
        :return: int
        """
        if sys.byteorder == "little":
            data = self._read_byte(address) | (self._read_byte(address + 1) << 8)
        else:
            data = (self._read_byte(address) << 8) | self._read_byte(address + 1)
        return data

    def _write_byte(self, address: int, value: int) -> None:
        """
        Write a byte to memory[address].

        Write a byte to memory at the specified address. As the bus is being
        access at the cost of one (1) cycle per byte written. The Memory class
        will verify the memory address used and value being written to be both
        valid.

        :param int address: The memory address to write to.
        :param int value: The byte value to write.
        """
        self.memory[address] = value
        self.cycles += 1

    def _write_word(self, address: int, value: int) -> None:
        """
        Split a word to two bytes and write to memory.

        :param int address: The memory address to write to.
        :param int value: The word value (2 bytes) to write.
        """
        if sys.byteorder == "little":
            self._write_byte(address, value & 0xFF)
            self._write_byte(address + 1, (value >> 8) & 0xFF)
        else:
            self._write_byte(address, (value >> 8) & 0xFF)
            self._write_byte(address + 1, value & 0xFF)

    def _read_register_a(self) -> int:
        """
        Read the A register.

        :return: Value from Accumulator
        :rtype: int
        """
        self.cycles += 1
        return self.reg_a

    def _read_register_x(self) -> int:
        """
        Read the X register.

        :return: Value from X register
        :rtype: int
        """
        self.cycles += 1
        return self.reg_x

    def _read_register_y(self) -> int:
        """
        Read the Y register.

        :return: Value from Y register
        :rtype: int
        """
        self.cycles += 1
        return self.reg_y

    def push(self, data: int) -> None:
        """
        Push data, one (1) byte, to stack.

        :param int data: The byte to store on the stack
        :return: None
        """
        self.memory[self.stack_pointer] = data
        self.stack_pointer = 0x0100 + ((self.stack_pointer - 1) & 0xFF)
        self.cycles += 1

    def pop(self) -> int:
        """
        Pop data, one (1) byte, from stack.

        :return: The byte read from the stack
        :rtype: int
        """
        self.stack_pointer = 0x0100 + ((self.stack_pointer + 1) & 0xFF)
        self.cycles += 1
        return self.memory[self.stack_pointer]

    def _evaluate_flag_n(self, data: int) -> None:
        """
        Evaluate Negative Flag.

        :param int data: The data to evaluate
        :return: None
        """
        self.flag_n = (data & 0x80) != 0

    def _evaluate_flag_z(self, data: int) -> None:
        """
        Evaluate the Zero Flag.

        :param int data: The data to evaluate
        """
        if data == 0:
            self.flag_z = True
        else:
            self.flag_z = False

    def _evaluate_flags_nz(self, data: int) -> None:
        """
        Evaluate both the Negative and Zero Flag.

        :param int data: The data to evaluate
        """
        self._evaluate_flag_n(data)
        self._evaluate_flag_z(data)

    def _read_arithmetic_operand(self, addressing: str) -> int:
        """Read an operand using an arithmetic instruction's addressing mode."""
        if addressing == "imm":
            value = self._fetch_byte()
        elif addressing == "zp":
            value = self._read_byte(self._fetch_byte())
        elif addressing == "zpx":
            address = (self._fetch_byte() + self.reg_x) & 0xFF
            self.cycles += 1
            value = self._read_byte(address)
        elif addressing == "abs":
            value = self._read_byte(self._fetch_word())
        elif addressing in ("abx", "aby"):
            base = self._fetch_word()
            offset = self.reg_x if addressing == "abx" else self.reg_y
            if ((base & 0xFF) + offset) > 0xFF:
                self.cycles += 1
            value = self._read_byte((base + offset) & 0xFFFF)
        elif addressing == "inx":
            pointer = (self._fetch_byte() + self.reg_x) & 0xFF
            low = self._read_byte(pointer)
            high = self._read_byte((pointer + 1) & 0xFF)
            self.cycles += 1
            value = self._read_byte(low | (high << 8))
        elif addressing == "iny":
            pointer = self._fetch_byte()
            low = self._read_byte(pointer)
            high = self._read_byte((pointer + 1) & 0xFF)
            base = low | (high << 8)
            if ((base & 0xFF) + self.reg_y) > 0xFF:
                self.cycles += 1
            value = self._read_byte((base + self.reg_y) & 0xFFFF)
        else:
            raise ValueError(f"Unsupported arithmetic addressing mode: {addressing}")
        return value

    def _adc(self, operand: int) -> None:
        """Add an operand and the carry flag to the accumulator."""
        binary_sum = self.reg_a + operand + int(self.flag_c)
        result = binary_sum & 0xFF
        self.flag_v = bool((~(self.reg_a ^ operand) & (self.reg_a ^ result)) & 0x80)
        self._evaluate_flags_nz(result)

        if self.flag_d:
            low_sum = (self.reg_a & 0x0F) + (operand & 0x0F) + int(self.flag_c)
            if low_sum > 0x09:
                low_sum = ((low_sum + 0x06) & 0x0F) + 0x10
            result = (self.reg_a & 0xF0) + (operand & 0xF0) + low_sum
            self.flag_n = bool(result & 0x80)
            self.flag_v = bool((~(self.reg_a ^ operand) & (self.reg_a ^ result)) & 0x80)
            if result >= 0xA0:
                result += 0x60
            self.flag_c = result > 0xFF
            result &= 0xFF
        else:
            self.flag_c = binary_sum > 0xFF

        self.reg_a = result

    def _sbc(self, operand: int) -> None:
        """Subtract an operand and borrow from the accumulator."""
        borrow = 1 - int(self.flag_c)
        binary_difference = self.reg_a - operand - borrow
        result = binary_difference & 0xFF
        self.flag_v = bool(((self.reg_a ^ result) & (self.reg_a ^ operand)) & 0x80)
        self.flag_c = binary_difference >= 0

        if self.flag_d:
            low_difference = (self.reg_a & 0x0F) - (operand & 0x0F) - borrow
            if low_difference < 0:
                low_difference = ((low_difference - 0x06) & 0x0F) - 0x10
            result = (self.reg_a & 0xF0) - (operand & 0xF0) + low_difference
            if result < 0:
                result -= 0x60
            result &= 0xFF

        self.reg_a = result
        self._evaluate_flags_nz(binary_difference & 0xFF)

    def _compare(self, register: int, operand: int) -> None:
        """Compare a register with an operand and update C, N, and Z."""
        difference = (register - operand) & 0xFF
        self.flag_c = register >= operand
        self._evaluate_flags_nz(difference)

    def _shift_byte(self, value: int, operation: str) -> int:
        """Shift or rotate a byte and update C, N, and Z."""
        value &= 0xFF
        if operation == "asl":
            self.flag_c = bool(value & 0x80)
            result = (value << 1) & 0xFF
        elif operation == "lsr":
            self.flag_c = bool(value & 0x01)
            result = value >> 1
        elif operation == "rol":
            carry = self.flag_c
            self.flag_c = bool(value & 0x80)
            result = ((value << 1) | int(carry)) & 0xFF
        elif operation == "ror":
            carry = self.flag_c
            self.flag_c = bool(value & 0x01)
            result = (value >> 1) | (int(carry) << 7)
        else:
            raise ValueError(f"Unsupported shift operation: {operation}")

        self._evaluate_flags_nz(result)
        return result

    def _shift(self, addressing: str, operation: str) -> None:
        """Execute a shift or rotate using the requested addressing mode."""
        if addressing == "acc":
            self.reg_a = self._shift_byte(self.reg_a, operation)
            self.cycles += 1
            return

        if addressing == "zp":
            address = self._fetch_byte()
        elif addressing == "zpx":
            address = (self._fetch_byte() + self.reg_x) & 0xFF
            self.cycles += 1
        elif addressing == "abs":
            address = self._fetch_word()
        elif addressing == "abx":
            address = (self._fetch_word() + self.reg_x) & 0xFFFF
            self.cycles += 1
        else:
            raise ValueError(f"Unsupported shift addressing mode: {addressing}")

        result = self._shift_byte(self._read_byte(address), operation)
        self._write_byte(address, result)
        self.cycles += 1

    def _ins_asl_acc(self) -> None:
        """ASL - Arithmetic Shift Left, Accumulator."""
        self._shift("acc", "asl")

    def _ins_asl_zp(self) -> None:
        """ASL - Arithmetic Shift Left, Zero Page."""
        self._shift("zp", "asl")

    def _ins_asl_zpx(self) -> None:
        """ASL - Arithmetic Shift Left, Zero Page, X."""
        self._shift("zpx", "asl")

    def _ins_asl_abs(self) -> None:
        """ASL - Arithmetic Shift Left, Absolute."""
        self._shift("abs", "asl")

    def _ins_asl_abx(self) -> None:
        """ASL - Arithmetic Shift Left, Absolute, X."""
        self._shift("abx", "asl")

    def _ins_lsr_acc(self) -> None:
        """LSR - Logical Shift Right, Accumulator."""
        self._shift("acc", "lsr")

    def _ins_lsr_zp(self) -> None:
        """LSR - Logical Shift Right, Zero Page."""
        self._shift("zp", "lsr")

    def _ins_lsr_zpx(self) -> None:
        """LSR - Logical Shift Right, Zero Page, X."""
        self._shift("zpx", "lsr")

    def _ins_lsr_abs(self) -> None:
        """LSR - Logical Shift Right, Absolute."""
        self._shift("abs", "lsr")

    def _ins_lsr_abx(self) -> None:
        """LSR - Logical Shift Right, Absolute, X."""
        self._shift("abx", "lsr")

    def _ins_rol_acc(self) -> None:
        """ROL - Rotate Left, Accumulator."""
        self._shift("acc", "rol")

    def _ins_rol_zp(self) -> None:
        """ROL - Rotate Left, Zero Page."""
        self._shift("zp", "rol")

    def _ins_rol_zpx(self) -> None:
        """ROL - Rotate Left, Zero Page, X."""
        self._shift("zpx", "rol")

    def _ins_rol_abs(self) -> None:
        """ROL - Rotate Left, Absolute."""
        self._shift("abs", "rol")

    def _ins_rol_abx(self) -> None:
        """ROL - Rotate Left, Absolute, X."""
        self._shift("abx", "rol")

    def _ins_ror_acc(self) -> None:
        """ROR - Rotate Right, Accumulator."""
        self._shift("acc", "ror")

    def _ins_ror_zp(self) -> None:
        """ROR - Rotate Right, Zero Page."""
        self._shift("zp", "ror")

    def _ins_ror_zpx(self) -> None:
        """ROR - Rotate Right, Zero Page, X."""
        self._shift("zpx", "ror")

    def _ins_ror_abs(self) -> None:
        """ROR - Rotate Right, Absolute."""
        self._shift("abs", "ror")

    def _ins_ror_abx(self) -> None:
        """ROR - Rotate Right, Absolute, X."""
        self._shift("abx", "ror")

    def _ins_jmp_abs(self) -> None:
        """
        JMP (0x4C) - Jump, Absolute.

        Set the program counter to the absolute address following the opcode.
        The instruction costs 3 bytes and 3 cycles to complete.
        """
        self.program_counter = self._fetch_word()

    def _ins_jmp_ind(self) -> None:
        """
        JMP (0x6C) - Jump, Indirect.

        Load a target address from the pointer following the opcode. The NMOS
        6502 wraps the high-byte read within the pointer's page when the pointer
        low byte is 0xFF.
        The instruction costs 3 bytes and 5 cycles to complete.
        """
        pointer = self._fetch_word()
        high_address = (pointer & 0xFF00) | ((pointer + 1) & 0xFF)
        self.program_counter = self._read_byte(pointer) | (
            self._read_byte(high_address) << 8
        )

    def _ins_jsr_abs(self) -> None:
        """
        JSR (0x20) - Jump to Subroutine, Absolute.

        Push the address of the last operand byte onto the stack, high byte
        first, then set the program counter to the absolute target address.
        The instruction costs 3 bytes and 6 cycles to complete.
        """
        target = self._fetch_word()
        return_address = self.program_counter - 1
        self.push(return_address >> 8)
        self.push(return_address & 0xFF)
        self.program_counter = target
        self.cycles += 1

    def _ins_rts_imp(self) -> None:
        """
        RTS (0x60) - Return from Subroutine, Implied.

        Pull the return address from the stack and resume at the byte following
        the subroutine call. The instruction costs 1 byte and 6 cycles.
        """
        low = self.pop()
        high = self.pop()
        self.program_counter = ((high << 8) | low) + 1
        self.cycles += 3

    def _ins_brk_imp(self) -> None:
        """
        BRK (0x00) - Force Interrupt.

        Skip the padding byte, push the return address and processor status,
        disable interrupts, and load the interrupt vector.
        The instruction costs 1 byte plus padding and 7 cycles to complete.
        """
        self.program_counter &= 0xFFFF
        self._fetch_byte()
        self.program_counter &= 0xFFFF
        self.push(self.program_counter >> 8)
        self.push(self.program_counter & 0xFF)

        flags = 0x30
        if self.flag_n:
            flags |= 1 << 7
        if self.flag_v:
            flags |= 1 << 6
        if self.flag_d:
            flags |= 1 << 3
        if self.flag_i:
            flags |= 1 << 2
        if self.flag_z:
            flags |= 1 << 1
        if self.flag_c:
            flags |= 1 << 0
        self.push(flags)

        self.flag_i = True
        self.flag_b = True
        self.program_counter = self._read_byte(0xFFFE) | (self._read_byte(0xFFFF) << 8)

    def _ins_rti_imp(self) -> None:
        """
        RTI (0x40) - Return from Interrupt.

        Restore the processor status and program counter from the stack.
        The instruction costs 1 byte and 6 cycles to complete.
        """
        flags = self.pop()
        self.flag_n = bool(flags & (1 << 7))
        self.flag_v = bool(flags & (1 << 6))
        self.flag_d = bool(flags & (1 << 3))
        self.flag_i = bool(flags & (1 << 2))
        self.flag_z = bool(flags & (1 << 1))
        self.flag_c = bool(flags & (1 << 0))
        low = self.pop()
        high = self.pop()
        self.program_counter = (high << 8) | low
        self.cycles += 2

    def _branch(self, condition: bool) -> None:
        """Branch by a signed relative offset when the condition is true."""
        self.program_counter &= 0xFFFF
        offset = self._fetch_byte()
        self.program_counter &= 0xFFFF
        origin = self.program_counter
        if offset >= 0x80:
            offset -= 0x100

        if condition:
            target = (origin + offset) & 0xFFFF
            self.cycles += 1
            if (origin & 0xFF00) != (target & 0xFF00):
                self.cycles += 1
            self.program_counter = target

    def _ins_bcc_rel(self) -> None:
        """BCC - Branch on Carry Clear."""
        self._branch(not self.flag_c)

    def _ins_bcs_rel(self) -> None:
        """BCS - Branch on Carry Set."""
        self._branch(self.flag_c)

    def _ins_beq_rel(self) -> None:
        """BEQ - Branch on Equal."""
        self._branch(self.flag_z)

    def _ins_bmi_rel(self) -> None:
        """BMI - Branch on Minus."""
        self._branch(self.flag_n)

    def _ins_bne_rel(self) -> None:
        """BNE - Branch on Not Equal."""
        self._branch(not self.flag_z)

    def _ins_bpl_rel(self) -> None:
        """BPL - Branch on Plus."""
        self._branch(not self.flag_n)

    def _ins_bvc_rel(self) -> None:
        """BVC - Branch on Overflow Clear."""
        self._branch(not self.flag_v)

    def _ins_bvs_rel(self) -> None:
        """BVS - Branch on Overflow Set."""
        self._branch(self.flag_v)

    def execute(self, cycles: int = 0) -> None:
        """
        Execute code for X amount of cycles. Or until a breakpoint is reached.

        :param cycles: The number of cycles to execute
        :return: None
        """
        while (self.cycles < cycles) or (cycles == 0):
            opcode = self._fetch_byte()
            method_name = (
                "_ins_" + self._OPCODES[opcode] + "_" + self._ADDRESSING[opcode]
            )
            getattr(self, method_name)()

    def _ins_nop_imp(self) -> None:
        """
        NOP - No Operation.

        :return: None
        """
        self.cycles += 1

    def _ins_clc_imp(self) -> None:
        """
        CLC (0x18) - Clear Carry Flag.

        Sets the carry flag to 0.

        Assembly example:
        ```
        CLC
        ```

        Affected flags:
        - Carry Flag: Set to 0

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.flag_c = False
        self.cycles += 1

    def _ins_cld_imp(self) -> None:
        """
        CLD (0xD8) - Clear Decimal Mode.

        Sets the decimal mode flag to 0.

        Assembly example:
        ```
        CLD
        ```

        Affected flags:
        - Decimal Flag: Set to 0

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.flag_d = False
        self.cycles += 1

    def _ins_cli_imp(self) -> None:
        """
        CLI (0x58) - Clear Interrupt Disable.

        Sets the interrupt disable flag to 0.

        Assembly example:
        ```
        CLI
        ```

        Affected flags:
        - Interrupt Disable Flag: Set to 0

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.flag_i = False
        self.cycles += 1

    def _ins_clv_imp(self) -> None:
        """
        CLV (0xB8) - Clear Overflow Flag.

        Sets the overflow flag to 0.

        Assembly example:
        ```
        CLV
        ```

        Affected flags:
        - Overflow Flag: Set to 0

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.flag_v = False
        self.cycles += 1

    def _ins_dec_zp(self) -> None:
        """
        DEC - Decrement Memory, Zero Page.

        :return: None
        """
        address = self._fetch_byte()
        self._write_byte(address, self._read_byte(address) - 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_dec_zpx(self) -> None:
        """
        DEC - Decrement Memory, Zero Page, X.

        :return: None
        """
        address = (self._fetch_byte() + self._read_register_x()) & 0xFF
        self._write_byte(address, self._read_byte(address) - 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_dec_abs(self) -> None:
        """
        DEC - Decrement Memory, Absolute.

        :return: None
        """
        address = self._fetch_word()
        self._write_byte(address, self._read_byte(address) - 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_dec_abx(self) -> None:
        """
        DEC - Decrement Memory, Absolute, X.

        :return: None
        """
        address = self._fetch_word() + self._read_register_x()
        self._write_byte(address, self._read_byte(address) - 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_dex_imp(self) -> None:
        """
        DEX - Decrement X Register.

        :return: None
        """
        self.reg_x = self._read_register_x() - 1
        self._evaluate_flags_nz(self.reg_x)

    def _ins_dey_imp(self) -> None:
        """
        DEY - Decrement Y Register.

        :return: None
        """
        self.reg_y = self._read_register_y() - 1
        self._evaluate_flags_nz(self.reg_y)

    def _ins_inc_zp(self) -> None:
        """
        INC (0xE6) - Increment Memory, Zero Page.

        Add one (1) to the value stored at the memory location that is after
        the opcode and then evaluate the result for flags Zero and Negative.
        The memory location is a single byte and within the Zero Page memory
        range of 0-255.

        Assembly example:
        ```
        INC nn
        ```

        Affected flags:
        - Zero Flag: Set if the result of the increment operation is 0
        - Negative Flag: Set if bit 7 of the result of the increment operation is set

        The instruction costs 2 bytes and 5 cycles to complete.
        """
        address = self._fetch_byte()
        self._write_byte(address, self._read_byte(address) + 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_inc_zpx(self) -> None:
        """
        INC (0xF6) - Increment Memory, Zero Page, X.

        Add one (1) to the value stored at the memory location that is after
        the opcode and then evaluate the result for flags Zero and Negative.
        The memory location is a single byte and within the Zero Page memory
        range of 0-255.

        Assembly example:
        ```
        LDX #nn
        INC nn,X
        ```

        Affected flags:
        - Zero Flag: Set if the result of the increment operation is 0
        - Negative Flag: Set if bit 7 of the result of the increment operation is set

        The instruction costs 2 bytes and 6 cycles to complete.
        """
        address = (self._fetch_byte() + self._read_register_x()) & 0xFF
        self._write_byte(address, self._read_byte(address) + 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_inc_abs(self) -> None:
        """
        INC (0xEE) - Increment Memory, Absolute.

        Add one (1) to the value stored at the memory location that is after
        the opcode and then evaluate the result for flags Zero and Negative. The
        memory location are two bytes and can address any memory location.

        Assembly example:
        ```
        INC nnnn
        ```

        Affected flags:
        - Zero Flag: Set if the result of the increment operation is 0
        - Negative Flag: Set if bit 7 of the result of the increment operation is set

        The instruction costs 3 bytes and 6 cycles to complete.
        """
        address = self._fetch_word()
        self._write_byte(address, self._read_byte(address) + 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_inc_abx(self) -> None:
        """
        INC (0xFE) - Increment Memory, Absolute, X.

        Add one (1) to the value stored at the memory location that is after
        the opcode and then evaluate the result for flags Zero and Negative. The
        memory location are two bytes and can address any memory location. The
        value in register X is added to the memory location before the value is
        read and incremented. The value in register X is used to point to the
        memory location of the value to be read and incremented.

        Assembly example:
        ```
        LDX #nn
        INC nnnn,X
        ```

        Affected flags:
        - Zero Flag: Set if the result of the increment operation is 0
        - Negative Flag: Set if bit 7 of the result of the increment operation is set

        The instruction costs 3 bytes and 7 cycles to complete.
        """
        address = self._fetch_word() + self._read_register_x()
        self._write_byte(address, self._read_byte(address) + 1)
        self._evaluate_flags_nz(self.memory[address])
        self.cycles += 1

    def _ins_inx_imp(self) -> None:
        """
        INX (0xE8) - Increment X Register.

        Add one (1) to the value stored in the X register and then evaluate
        the result for flags Zero and Negative.

        Assembly example:
        ```
        INX
        ```

        Affected flags:
        - Zero Flag: Set if the result of the increment operation is 0
        - Negative Flag: Set if bit 7 of the result of the increment operation is set

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.reg_x = self._read_register_x() + 1
        self._evaluate_flags_nz(self.reg_x)

    def _ins_iny_imp(self) -> None:
        """
        INY (0xC8) - Increment Y Register.

        Add one (1) to the value stored in the Y register and then evaluate
        the result for flags Zero and Negative.

        Assembly example:
        ```
        INY
        ```

        Affected flags:
        - Zero Flag: Set if the result of the increment operation is 0
        - Negative Flag: Set if bit 7 of the result of the increment operation is set

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.reg_y = self._read_register_y() + 1
        self._evaluate_flags_nz(self.reg_y)

    def _ins_adc_imm(self) -> None:
        self._adc(self._read_arithmetic_operand("imm"))

    def _ins_adc_zp(self) -> None:
        self._adc(self._read_arithmetic_operand("zp"))

    def _ins_adc_zpx(self) -> None:
        self._adc(self._read_arithmetic_operand("zpx"))

    def _ins_adc_abs(self) -> None:
        self._adc(self._read_arithmetic_operand("abs"))

    def _ins_adc_abx(self) -> None:
        self._adc(self._read_arithmetic_operand("abx"))

    def _ins_adc_aby(self) -> None:
        self._adc(self._read_arithmetic_operand("aby"))

    def _ins_adc_inx(self) -> None:
        self._adc(self._read_arithmetic_operand("inx"))

    def _ins_adc_iny(self) -> None:
        self._adc(self._read_arithmetic_operand("iny"))

    def _ins_sbc_imm(self) -> None:
        self._sbc(self._read_arithmetic_operand("imm"))

    def _ins_sbc_zp(self) -> None:
        self._sbc(self._read_arithmetic_operand("zp"))

    def _ins_sbc_zpx(self) -> None:
        self._sbc(self._read_arithmetic_operand("zpx"))

    def _ins_sbc_abs(self) -> None:
        self._sbc(self._read_arithmetic_operand("abs"))

    def _ins_sbc_abx(self) -> None:
        self._sbc(self._read_arithmetic_operand("abx"))

    def _ins_sbc_aby(self) -> None:
        self._sbc(self._read_arithmetic_operand("aby"))

    def _ins_sbc_inx(self) -> None:
        self._sbc(self._read_arithmetic_operand("inx"))

    def _ins_sbc_iny(self) -> None:
        self._sbc(self._read_arithmetic_operand("iny"))

    def _ins_cmp_imm(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("imm"))

    def _ins_cmp_zp(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("zp"))

    def _ins_cmp_zpx(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("zpx"))

    def _ins_cmp_abs(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("abs"))

    def _ins_cmp_abx(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("abx"))

    def _ins_cmp_aby(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("aby"))

    def _ins_cmp_inx(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("inx"))

    def _ins_cmp_iny(self) -> None:
        self._compare(self.reg_a, self._read_arithmetic_operand("iny"))

    def _ins_cpx_imm(self) -> None:
        self._compare(self.reg_x, self._read_arithmetic_operand("imm"))

    def _ins_cpx_zp(self) -> None:
        self._compare(self.reg_x, self._read_arithmetic_operand("zp"))

    def _ins_cpx_abs(self) -> None:
        self._compare(self.reg_x, self._read_arithmetic_operand("abs"))

    def _ins_cpy_imm(self) -> None:
        self._compare(self.reg_y, self._read_arithmetic_operand("imm"))

    def _ins_cpy_zp(self) -> None:
        self._compare(self.reg_y, self._read_arithmetic_operand("zp"))

    def _ins_cpy_abs(self) -> None:
        self._compare(self.reg_y, self._read_arithmetic_operand("abs"))

    def _ins_and_imm(self) -> None:
        """
        AND (0x29) - AND accumulator with an immediate value.

        ANDs the accumulator with the byte following the opcode and updates
        the Zero and Negative flags.
        """
        self.reg_a &= self._fetch_byte()
        self._evaluate_flags_nz(self.reg_a)

    def _ins_and_zp(self) -> None:
        """
        AND (0x25) - AND accumulator with a zero-page value.

        ANDs the accumulator with the byte at the zero-page address following
        the opcode and updates the Zero and Negative flags.
        """
        self.reg_a &= self._read_byte(self._fetch_byte())
        self._evaluate_flags_nz(self.reg_a)

    def _ins_and_zpx(self) -> None:
        """
        AND (0x35) - AND accumulator with a zero-page, X value.

        ANDs the accumulator with the value at the zero-page address plus X.
        """
        address = (self._fetch_byte() + self.reg_x) & 0xFF
        self.reg_a &= self._read_byte(address)
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 1

    def _ins_and_abs(self) -> None:
        """
        AND (0x2D) - AND accumulator with an absolute value.

        ANDs the accumulator with the byte at the absolute address following
        the opcode.
        """
        self.reg_a &= self._read_byte(self._fetch_word())
        self._evaluate_flags_nz(self.reg_a)

    def _ins_and_abx(self) -> None:
        """
        AND (0x3D) - AND accumulator with an absolute, X value.

        ANDs the accumulator with the value at the absolute address plus X.
        """
        address = self._fetch_word()
        self.reg_a &= self._read_byte((address + self.reg_x) & 0xFFFF)
        self._evaluate_flags_nz(self.reg_a)
        if ((address & 0xFF) + self.reg_x) > 0xFF:
            self.cycles += 1

    def _ins_and_aby(self) -> None:
        """
        AND (0x39) - AND accumulator with an absolute, Y value.

        ANDs the accumulator with the value at the absolute address plus Y.
        """
        address = self._fetch_word()
        self.reg_a &= self._read_byte((address + self.reg_y) & 0xFFFF)
        self._evaluate_flags_nz(self.reg_a)
        if ((address & 0xFF) + self.reg_y) > 0xFF:
            self.cycles += 1

    def _ins_and_inx(self) -> None:
        """
        AND (0x21) - AND accumulator with an indexed-indirect value.

        ANDs the accumulator with the value addressed by (zero page + X).
        """
        pointer = (self._fetch_byte() + self.reg_x) & 0xFF
        low = self._read_byte(pointer)
        high = self._read_byte((pointer + 1) & 0xFF)
        self.reg_a &= self._read_byte(low | (high << 8))
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 1

    def _ins_and_iny(self) -> None:
        """
        AND (0x31) - AND accumulator with an indirect-indexed value.

        ANDs the accumulator with the value addressed by the zero-page pointer
        plus Y.
        """
        pointer = self._fetch_byte()
        low = self._read_byte(pointer)
        high = self._read_byte((pointer + 1) & 0xFF)
        base = low | (high << 8)
        address = (base + self.reg_y) & 0xFFFF
        self.reg_a &= self._read_byte(address)
        self._evaluate_flags_nz(self.reg_a)
        if ((base & 0xFF) + self.reg_y) > 0xFF:
            self.cycles += 1

    def _ins_eor_imm(self) -> None:
        """
        EOR (0x49) - Exclusive-OR accumulator with an immediate value.

        Exclusive-ORs the accumulator with the byte following the opcode and
        updates the Zero and Negative flags.
        """
        self.reg_a ^= self._fetch_byte()
        self._evaluate_flags_nz(self.reg_a)

    def _ins_eor_zp(self) -> None:
        """
        EOR (0x45) - Exclusive-OR accumulator with a zero-page value.

        Exclusive-ORs the accumulator with the byte at the zero-page address.
        """
        self.reg_a ^= self._read_byte(self._fetch_byte())
        self._evaluate_flags_nz(self.reg_a)

    def _ins_eor_zpx(self) -> None:
        """
        EOR (0x55) - Exclusive-OR accumulator with a zero-page, X value.

        Exclusive-ORs the accumulator with the value at the zero-page address
        plus X.
        """
        address = (self._fetch_byte() + self.reg_x) & 0xFF
        self.reg_a ^= self._read_byte(address)
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 1

    def _ins_eor_abs(self) -> None:
        """
        EOR (0x4D) - Exclusive-OR accumulator with an absolute value.

        Exclusive-ORs the accumulator with the byte at the absolute address.
        """
        self.reg_a ^= self._read_byte(self._fetch_word())
        self._evaluate_flags_nz(self.reg_a)

    def _ins_eor_abx(self) -> None:
        """
        EOR (0x5D) - Exclusive-OR accumulator with an absolute, X value.

        Exclusive-ORs the accumulator with the value at the absolute address
        plus X.
        """
        address = self._fetch_word()
        self.reg_a ^= self._read_byte((address + self.reg_x) & 0xFFFF)
        self._evaluate_flags_nz(self.reg_a)
        if ((address & 0xFF) + self.reg_x) > 0xFF:
            self.cycles += 1

    def _ins_eor_aby(self) -> None:
        """
        EOR (0x59) - Exclusive-OR accumulator with an absolute, Y value.

        Exclusive-ORs the accumulator with the value at the absolute address
        plus Y.
        """
        address = self._fetch_word()
        self.reg_a ^= self._read_byte((address + self.reg_y) & 0xFFFF)
        self._evaluate_flags_nz(self.reg_a)
        if ((address & 0xFF) + self.reg_y) > 0xFF:
            self.cycles += 1

    def _ins_eor_inx(self) -> None:
        """
        EOR (0x41) - Exclusive-OR accumulator with an indexed-indirect value.

        Exclusive-ORs the accumulator with the value addressed by (zero page + X).
        """
        pointer = (self._fetch_byte() + self.reg_x) & 0xFF
        low = self._read_byte(pointer)
        high = self._read_byte((pointer + 1) & 0xFF)
        self.reg_a ^= self._read_byte(low | (high << 8))
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 1

    def _ins_eor_iny(self) -> None:
        """
        EOR (0x51) - Exclusive-OR accumulator with an indirect-indexed value.

        Exclusive-ORs the accumulator with the value addressed by the
        zero-page pointer plus Y.
        """
        pointer = self._fetch_byte()
        low = self._read_byte(pointer)
        high = self._read_byte((pointer + 1) & 0xFF)
        base = low | (high << 8)
        address = (base + self.reg_y) & 0xFFFF
        self.reg_a ^= self._read_byte(address)
        self._evaluate_flags_nz(self.reg_a)
        if ((base & 0xFF) + self.reg_y) > 0xFF:
            self.cycles += 1

    def _ins_ora_imm(self) -> None:
        """
        ORA (0x09) - OR accumulator with an immediate value.

        ORs the accumulator with the byte following the opcode and updates
        the Zero and Negative flags.
        """
        self.reg_a |= self._fetch_byte()
        self._evaluate_flags_nz(self.reg_a)

    def _ins_ora_zp(self) -> None:
        """
        ORA (0x05) - OR accumulator with a zero-page value.

        ORs the accumulator with the byte at the zero-page address.
        """
        self.reg_a |= self._read_byte(self._fetch_byte())
        self._evaluate_flags_nz(self.reg_a)

    def _ins_ora_zpx(self) -> None:
        """
        ORA (0x15) - OR accumulator with a zero-page, X value.

        ORs the accumulator with the value at the zero-page address plus X.
        """
        address = (self._fetch_byte() + self.reg_x) & 0xFF
        self.reg_a |= self._read_byte(address)
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 1

    def _ins_ora_abs(self) -> None:
        """
        ORA (0x0D) - OR accumulator with an absolute value.

        ORs the accumulator with the byte at the absolute address.
        """
        self.reg_a |= self._read_byte(self._fetch_word())
        self._evaluate_flags_nz(self.reg_a)

    def _ins_ora_abx(self) -> None:
        """
        ORA (0x1D) - OR accumulator with an absolute, X value.

        ORs the accumulator with the value at the absolute address plus X.
        """
        address = self._fetch_word()
        self.reg_a |= self._read_byte((address + self.reg_x) & 0xFFFF)
        self._evaluate_flags_nz(self.reg_a)
        if ((address & 0xFF) + self.reg_x) > 0xFF:
            self.cycles += 1

    def _ins_ora_aby(self) -> None:
        """
        ORA (0x19) - OR accumulator with an absolute, Y value.

        ORs the accumulator with the value at the absolute address plus Y.
        """
        address = self._fetch_word()
        self.reg_a |= self._read_byte((address + self.reg_y) & 0xFFFF)
        self._evaluate_flags_nz(self.reg_a)
        if ((address & 0xFF) + self.reg_y) > 0xFF:
            self.cycles += 1

    def _ins_ora_inx(self) -> None:
        """
        ORA (0x01) - OR accumulator with an indexed-indirect value.

        ORs the accumulator with the value addressed by (zero page + X).
        """
        pointer = (self._fetch_byte() + self.reg_x) & 0xFF
        low = self._read_byte(pointer)
        high = self._read_byte((pointer + 1) & 0xFF)
        self.reg_a |= self._read_byte(low | (high << 8))
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 1

    def _ins_ora_iny(self) -> None:
        """
        ORA (0x11) - OR accumulator with an indirect-indexed value.

        ORs the accumulator with the value addressed by the zero-page pointer
        plus Y.
        """
        pointer = self._fetch_byte()
        low = self._read_byte(pointer)
        high = self._read_byte((pointer + 1) & 0xFF)
        base = low | (high << 8)
        address = (base + self.reg_y) & 0xFFFF
        self.reg_a |= self._read_byte(address)
        self._evaluate_flags_nz(self.reg_a)
        if ((base & 0xFF) + self.reg_y) > 0xFF:
            self.cycles += 1

    def _ins_bit_zp(self) -> None:
        """
        BIT (0x24) - Test memory bits against the accumulator, zero page.

        Sets Zero from accumulator AND memory and sets N/V from memory bits
        7 and 6.
        """
        value = self._read_byte(self._fetch_byte())
        self.flag_z = (self.reg_a & value) == 0
        self.flag_n = bool(value & 0x80)
        self.flag_v = bool(value & 0x40)

    def _ins_bit_abs(self) -> None:
        """
        BIT (0x2C) - Test memory bits against the accumulator, absolute.

        Sets Zero from accumulator AND memory and sets N/V from memory bits
        7 and 6.
        """
        value = self._read_byte(self._fetch_word())
        self.flag_z = (self.reg_a & value) == 0
        self.flag_n = bool(value & 0x80)
        self.flag_v = bool(value & 0x40)

    def _ins_lda_imm(self) -> None:
        """
        LDA (0xA9) - Load Accumulator, Immediate.

        Load the value stored after the opcode directly into accumulator
        and then evaluate accumulator for flags Zero and Negative.

        Assembly example:
        ```
        LDA #nn
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 2 bytes and 2 cycles to complete.
        """
        self.reg_a = self._fetch_byte()
        self._evaluate_flags_nz(self.reg_a)

    def _ins_lda_zp(self) -> None:
        """
        LDA (0xA5) - Load Accumulator, Zero Page.

        Load the value stored at the memory location that is after the opcode
        directly into accumulator and then evaluate accumulator for flags Zero
        and Negative. The memory location is a single byte and within the Zero
        Page memory range of 0-255.

        Assembly example:
        ```
        LDA nn
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 2 bytes and 3 cycles to complete.
        """
        self.reg_a = self._read_byte(self._fetch_byte() & 0xFF)
        self._evaluate_flags_nz(self.reg_a)

    def _ins_lda_zpx(self) -> None:
        """
        LDA (0xB5) - Load Accumulator, Zero Page, X.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register X before copied
        directly into accumulator and then evaluate accumulator for flags Zero
        and Negative. The memory location is a single byte and within the Zero
        Page memory range of 0-255.

        Assembly example:
        ```
        LDX #nn
        LDA nn,X
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 2 bytes and 5 cycles to complete.
        """
        self.cycles += 1  # TODO: Why is the extra cycle required?
        self.reg_a = self._read_byte(
            (self._fetch_byte() + self._read_register_x()) & 0xFF
        )
        self._evaluate_flags_nz(self.reg_a)

    def _ins_lda_abs(self) -> None:
        """
        LDA (0xAD) - Load Accumulator, Absolute.

        Load the value stored at the memory location that is stored after the
        opcode before copied directly into accumulator and then evaluate
        accumulator for flags Zero and Negative. The memory location are two
        bytes and can address any memory location.

        Assembly example:
        ```
        LDA nnnn
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 3 bytes and 4 cycles to complete.
        """
        self.reg_a = self._read_byte(self._fetch_word())
        self._evaluate_flags_nz(self.reg_a)

    def _ins_lda_abx(self) -> None:
        """
        LDA (0xBD) - Load Accumulator, Absolute, X.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register X before copied
        directly into accumulator and then evaluate accumulator for flags Zero
        and Negative. The memory location are two bytes and can address any
        memory location.

        Assembly example:
        ```
        LDA nnnn,X
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 3 bytes and 4 (+1 if page crossed) cycles to complete.
        """
        address = self._fetch_word()
        self.reg_a = self._read_byte(address + self.reg_x)
        self._evaluate_flags_nz(self.reg_a)
        # Simulate page crossing
        if ((address & 0xFF) + self.reg_x) >= 0xFF:
            self.cycles += 1

    def _ins_lda_aby(self) -> None:
        """
        LDA (0xB9) - Load Accumulator, Absolute, Y.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register Y before copied
        directly into accumulator and then evaluate accumulator for flags Zero
        and Negative. The memory location are two bytes and can address any
        memory location.

        Assembly example:
        ```
        LDA nnnn,Y
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 3 bytes and 4 (+1 if page crossed) cycles to complete.
        """
        address = self._fetch_word()
        self.reg_a = self._read_byte(address + self.reg_y)
        self._evaluate_flags_nz(self.reg_a)
        # Simulate page crossing
        if ((address & 0xFF) + self.reg_y) >= 0xFF:
            self.cycles += 1

    def _ins_lda_inx(self) -> None:
        """
        LDA (0xA1) - Load Accumulator, Indexed Indirect.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register X before copied
        directly into accumulator and then evaluate accumulator for flags Zero
        and Negative. The memory location is a single byte and within the Zero
        Page memory range of 0-255. The value in register X is added to the
        memory location before the value is read. The value in register X is
        used to point to the memory location of the value to be read. The
        memory location is a single byte and within the Zero Page memory range
        of 0-255. The value in register X is added to the memory location
        before the value is read. The value in register X is used to point to
        the memory location of the value to be read. The value in register X is

        Assembly example:
        ```
        LDY #nn
        LDA (nn,X)
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 2 bytes and 6 cycles to complete.
        """
        self.reg_a = self._read_byte(
            self._read_word((self._fetch_byte() + self.reg_x) & 0xFF)
        )
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 1  # TODO: Why is the extra cycle required?

    def _ins_lda_iny(self) -> None:
        """
        LDA (0xB1) - Load Accumulator, Indirect Indexed.

        Load the value stored at the memory location that is after the opcode
        directly into accumulator and then evaluate accumulator for flags Zero
        and Negative. The memory location is a two-byte address that is
        calculated by adding the value of the Y register to the memory location
        specified by the instruction. The result is wrapped around to fit within
        the memory range (0-65535). For example:

        - 0x02 + 0x04 => 0x06
        - 0x02 + 0xFF => 0x01 (0x0101)

        Assembly example:
        ```
        LDY #nn
        LDA (nn),Y
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 2 bytes and 5 (+1 if page crossed) cycles to complete.
        """
        address = self._read_word(self._fetch_byte())
        self.reg_a = self._read_byte(address + self.reg_y)
        self._evaluate_flags_nz(self.reg_a)
        # Simulate page crossing
        if ((address & 0xFF) + self.reg_y) >= 0xFF:
            self.cycles += 1

    def _ins_ldx_imm(self) -> None:
        """
        LDX (0xA2) - Load X Register, Immediate.

        Load the value stored after the opcode directly into register X
        and then evaluate register X for flags Zero and Negative.

        Assembly example:
        ```
        LDX #$04
        ```

        Affected flags:
        - Zero Flag: Set if X = 0
        - Negative Flag: Set if bit 7 of X is set

        The instruction costs 2 bytes and 2 cycles to complete.
        """
        self.reg_x = self._fetch_byte()
        self._evaluate_flags_nz(self.reg_x)

    def _ins_ldx_zp(self) -> None:
        """
        LDX (0xA6) - Load X Register, Zero Page.

        Load the value stored at the memory location that is after the opcode
        directly into register X and then evaluate register X for flags Zero
        and Negative. The memory location is a single byte and within the Zero
        Page memory range of 0-255.

        Assembly example:
        ```
        LDX nn
        ```

        Affected flags:
        - Zero Flag: Set if X = 0
        - Negative Flag: Set if bit 7 of X is set

        The instruction costs 2 bytes and 3 cycles to complete.
        """
        self.reg_x = self._read_byte(self._fetch_byte())
        self._evaluate_flags_nz(self.reg_x)

    def _ins_ldx_zpy(self) -> None:
        """
        LDX (0xB6) - Load X Register, Zero Page, Y.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register Y before copied
        directly into register X and then evaluate register X for flags Zero
        and Negative. The memory location is a single byte and within the Zero
        Page memory range of 0-255. The value in register Y is added to the
        memory location before the value is read. The value in register Y is
        used to point to the memory location of the value to be read. The memory location is a single byte and within the Zero Page memory range of 0-255. The value in register Y is added to the memory location before the value is read. The value in register Y is used to point to the memory location of the value to be read. The value in register Y is added to the memory location before the value is read. The value in register Y is used to point to the memory location of the value to be read.

        Assembly example:
        ```
        LDX #nn
        LDX nn,Y
        ```

        Affected flags:
        - Zero Flag: Set if X = 0
        - Negative Flag: Set if bit 7 of X is set

        The instruction costs 2 bytes and 5 cycles to complete.
        """
        self.reg_x = self._read_byte(
            (self._fetch_byte() + self._read_register_y()) & 0xFF
        )
        self._evaluate_flags_nz(self.reg_x)
        self.cycles += 1  # TODO: Why is the extra cycle required?

    def _ins_ldx_abs(self) -> None:
        """
        LDX (0xAE) - Load X Register, Absolute.

        Load the value stored at the memory location that is stored after the
        opcode before copied directly into register X and then evaluate register X for flags Zero and Negative. The memory location are two
        bytes and can address any memory location.

        Assembly example:
        ```
        LDX nnnn
        ```

        Affected flags:
        - Zero Flag: Set if X = 0
        - Negative Flag: Set if bit 7 of X is set

        The instruction costs 3 bytes and 4 cycles to complete.
        """
        self.reg_x = self._read_byte(self._fetch_word())
        self._evaluate_flags_nz(self.reg_x)

    def _ins_ldx_aby(self) -> None:
        """
        LDX (0xBE) - Load X Register, Absolute, Y.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register Y before copied
        directly into register X and then evaluate register X for flags Zero
        and Negative. The memory location are two bytes and can address any
        memory location.

        Assembly example:
        ```
        LDX nnnn,Y
        ```

        Affected flags:
        - Zero Flag: Set if X = 0
        - Negative Flag: Set if bit 7 of X is set

        The instruction costs 3 bytes and 4 (+1 if page crossed) cycles to complete.
        """
        address = self._fetch_word()
        self.reg_x = self._read_byte(address + self.reg_y)
        self._evaluate_flags_nz(self.reg_x)
        # Simulate page crossing
        if ((address & 0xFF) + self.reg_y) >= 0xFF:
            self.cycles += 1

    def _ins_ldy_imm(self) -> None:
        """
        LDY (0x40) - Load Y Register, Immediate.

        Load the value stored after the opcode directly into register Y
        and then evaluate register Y for flags Zero and Negative.

        Assembly example:
        ```
        LDY #nn
        ```

        Affected flags:
        - Zero Flag: Set if Y = 0
        - Negative Flag: Set if bit 7 of Y is set

        The instruction costs 2 bytes and 2 cycles to complete.
        """
        self.reg_y = self._fetch_byte()
        self._evaluate_flags_nz(self.reg_y)

    def _ins_ldy_zp(self) -> None:
        """
        LDY (0xA4) - Load Y Register, Zero Page.

        Load the value stored at the memory location that is after the opcode
        directly into register Y and then evaluate register Y for flags Zero
        and Negative. The memory location is a single byte and within the Zero
        Page memory range of 0-255.
        Assembly example:

        Assembly example:
        ```
        LDY nn
        ```

        Affected flags:
        - Zero Flag: Set if Y = 0
        - Negative Flag: Set if bit 7 of Y is set

        The instruction costs 2 bytes and 3 cycles to complete.
        """
        self.reg_y = self._read_byte(self._fetch_byte())
        self._evaluate_flags_nz(self.reg_y)

    def _ins_ldy_zpx(self) -> None:
        """
        LDY (0xB4) - Load Y Register, Zero Page, X.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register X before copied
        directly into register Y and then evaluate register Y for flags Zero
        and Negative. The memory location is a single byte and within the Zero
        Page memory range of 0-255. The value in register X is added to the
        memory location before the value is read. The value in register X is
        used to point to the memory location of the value to be read. The
        memory location is a single byte and within the Zero Page memory range
        of 0-255. The value in register X is added to the memory location
        before the value is read. The value in register X is used to point to
        the memory location of the value to be read. The value in register X is

        Assembly example:
        ```
        LDY nn,X
        ```

        Affected flags:
        - Zero Flag: Set if Y = 0
        - Negative Flag: Set if bit 7 of Y is set

        The instruction costs 2 bytes and 5 cycles to complete.
        """
        self.reg_y = self._read_byte(
            (self._fetch_byte() + self._read_register_x()) & 0xFF
        )
        self._evaluate_flags_nz(self.reg_y)
        self.cycles += 1  # TODO: Why is the extra cycle required?

    def _ins_ldy_abs(self) -> None:
        """
        LDA (0xAC) - Load Y Register, Absolute.

        Load the value stored at the memory location that is stored after the
        opcode before copied directly into register Y and then evaluate
        register Y for flags Zero and Negative. The memory location are two
        bytes and can address any memory location.

        Assembly example:
        ```
        LDY nnnn
        ```

        Affected flags:
        - Zero Flag: Set if Y = 0
        - Negative Flag: Set if bit 7 of Y is set

        The instruction costs 3 bytes and 4 cycles to complete.
        """
        self.reg_y = self._read_byte(self._fetch_word())
        self._evaluate_flags_nz(self.reg_y)

    def _ins_ldy_abx(self) -> None:
        """
        LDA (0xBC) - Load Y Register, Absolute, X.

        Load the value stored at the memory location that is stored after the
        opcode and increased with the value in register X before copied
        directly into register Y and then evaluate register Y for flags Zero
        and Negative. The memory location are two bytes and can address any
        memory location.

        Assembly example:
        ```
        LDY nnnn,X
        ```

        Affected flags:
        - Zero Flag: Set if Y = 0
        - Negative Flag: Set if bit 7 of Y is set

        The instruction costs 3 bytes and 4 (+1 if page crossed) cycles to complete.
        """
        address = self._fetch_word()
        self.reg_y = self._read_byte(address + self.reg_x)
        self._evaluate_flags_nz(self.reg_y)
        # Simulate page crossing
        if ((address & 0xFF) + self.reg_x) >= 0xFF:
            self.cycles += 1

    def _ins_sec_imp(self) -> None:
        """
        SEC (0x38) - Set Carry Flag.

        Sets the carry flag to 1.

        Assembly example:
        ```
        SEC
        ```

        Affected flags:
        - Carry Flag: Set to 1

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.flag_c = True
        self.cycles += 1

    def _ins_sed_imp(self) -> None:
        """
        SED (0xF8) - Set Decimal Mode.

        Sets the decimal flag to 1.

        Assembly example:
        ```
        SED
        ```

        Affected flags:
        - Decimal Flag: Set to 1

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.flag_d = True
        self.cycles += 1

    def _ins_sei_imp(self) -> None:
        """
        SEI (0x78) - Set Interrupt Disable.

        Sets the interrupt disable flag to 1.

        Assembly example:
        ```
        SEI
        ```

        Affected flags:
        - Interrupt Disable Flag: Set to 1

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.flag_i = True
        self.cycles += 1

    def _ins_sta_zp(self) -> None:
        """
        STA (0x85) - Store Accumulator, Zero Page.

        Store the value in the accumulator at the memory location that is
        stored after the opcode. The memory location is a single byte and
        within the Zero Page memory range of 0-255. The value in the
        accumulator is written to the memory location without any modification.

        Assembly example:
        ```
        STA nn
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 3 cycles to complete.
        """
        self._write_byte(self._fetch_byte(), self.reg_a)

    def _ins_sta_zpx(self) -> None:
        """
        STA (0x95) - Store Accumulator, Zero Page, X.

        Store the value in the accumulator at the memory location that is
        stored after the opcode and increased with the value in register X. The
        memory location is a single byte and within the Zero Page memory range
        of 0-255. The value in the accumulator is written to the memory
        location without any modification.

        Assembly example:
        ```
        STA nn,X
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 4 cycles to complete.
        """
        self._write_byte((self._fetch_byte() + self.reg_x) & 0xFF, self.reg_a)

    def _ins_sta_abs(self) -> None:
        """
        STA (0x8D) - Store Accumulator, Absolute.

        Store the value in the accumulator at the memory location that is
        stored after the opcode. The memory location are two bytes and can
        address any memory location. The value in the accumulator is written to
        the memory location without any modification.

        Assembly example:
        ```
        STA nnnn
        ```

        Affected flags:
        - None

        The instruction costs 3 bytes and 4 cycles to complete.
        """
        self._write_byte(self._fetch_word(), self.reg_a)

    def _ins_sta_abx(self) -> None:
        """
        STA (0x9D) - Store Accumulator, Absolute, X.

        Store the value in the accumulator at the memory location that is
        stored after the opcode and increased with the value in register X. The
        memory location are two bytes and can address any memory location. The
        value in the accumulator is written to the memory location without any
        modification.

        Assembly example:
        ```
        STA nnnn,X
        ```

        Affected flags:
        - None

        The instruction costs 3 bytes and 5 cycles to complete.
        """
        self._write_byte(self._fetch_word() + self._read_register_x(), self.reg_a)

    def _ins_sta_aby(self) -> None:
        """
        STA (0x99) - Store Accumulator, Absolute, Y.

        Store the value in the accumulator at the memory location that is
        stored after the opcode and increased with the value in register Y. The
        memory location are two bytes and can address any memory location. The
        value in the accumulator is written to the memory location without any
        modification.

        Assembly example:
        ```
        STA nnnn,Y
        ```

        Affected flags:
        - None

        The instruction costs 3 bytes and 5 cycles to complete.
        """
        self._write_byte(self._fetch_word() + self._read_register_y(), self.reg_a)

    def _ins_sta_inx(self) -> None:
        """
        STA (0x81) - Store Accumulator, Indexed Indirect.

        Store the value in the accumulator at the memory location that is
        stored after the opcode and increased with the value in register X. The
        memory location is a single byte and within the Zero Page memory range
        of 0-255. The value in register X is added to the memory location before
        the value is read. The value in register X is used to point to the
        memory location of the value to be read. The memory location is a single
        byte and within the Zero Page memory range of 0-255. The value in
        register X is added to the memory location before the value is read. The
        value in register X is used to point to the memory location of the value
        to be read. The value in register X is added to the memory location
        before the value is read. The value in register X is used to point to
        the memory location of the value to be read.

        Assembly example:
        ```
        STA (nn,X)
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 6 cycles to complete.
        """
        self._write_byte(
            self._read_byte(self._read_word((self._fetch_byte() + self.reg_x) & 0xFF)),
            self.reg_a,
        )

    def _ins_sta_iny(self) -> None:
        """
        STA (0x91) - Store Accumulator, Indirect Indexed.

        Store the value in the accumulator at the memory location that is
        stored after the opcode and increased with the value in register Y. The
        memory location is a single byte and within the Zero Page memory range
        of 0-255. The value in register Y is added to the memory location before
        the value is read. The value in register Y is used to point to the
        memory location of the value to be read. The memory location is a single
        byte and within the Zero Page memory range of 0-255. The value in
        register Y is added to the memory location before the value is read. The
        value in register Y is used to point to the memory location of the value
        to be read. The value in register Y is added to the memory location
        before the value is read. The value in register Y is used to point to
        the memory location of the value to be read.

        Assembly example:
        ```
        STA (nn),Y
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 5 cycles to complete.
        """
        self._write_byte(
            self._read_byte(self._read_word(self._fetch_byte()) + self.reg_y),
            self.reg_a,
        )

    def _ins_stx_zp(self) -> None:
        """
        STX (0x86) - Store X Register, Zero Page.

        Store the value in register X at the memory location that is stored
        after the opcode. The memory location is a single byte and within the
        Zero Page memory range of 0-255. The value in register X is written to
        the memory location without any modification.

        Assembly example:
        ```
        STX nn
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 3 cycles to complete.
        """
        self._write_byte(self._fetch_byte(), self.reg_x)

    def _ins_stx_zpy(self) -> None:
        """
        STX (0x96) - Store X Register, Zero Page, Y.

        Store the value in register X at the memory location that is stored
        after the opcode and increased with the value in register Y. The memory
        location is a single byte and within the Zero Page memory range of
        0-255. The value in register Y is added to the memory location before
        the value is read. The value in register Y is used to point to the
        memory location of the value to be read. The memory location is a single
        byte and within the Zero Page memory range of 0-255. The value in
        register Y is added to the memory location before the value is read. The
        value in register Y is used to point to the memory location of the value
        to be read. The value in register Y is added to the memory location
        before the value is read. The value in register Y is used to point to
        the memory location of the value to be read.

        Assembly example:
        ```
        STX (nn),Y
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 5 cycles to complete.
        """
        self._write_byte(
            (self._fetch_byte() + self._read_register_y()) & 0xFF, self.reg_x
        )

    def _ins_stx_abs(self) -> None:
        """
        STX (0x8E) - Store X Register, Absolute.

        Store the value in register X at the memory location that is stored
        after the opcode. The memory location are two bytes and can address any
        memory location. The value in register X is written to the memory
        location without any modification.

        Assembly example:
        ```
        STX nnnn
        ```

        Affected flags:
        - None

        The instruction costs 3 bytes and 4 cycles to complete.
        """
        self._write_byte(self._fetch_word(), self.reg_x)

    def _ins_sty_zp(self) -> None:
        """
        STY (0x84) - Store Y Register, Zero Page.

        Store the value in register Y at the memory location that is stored
        after the opcode. The memory location is a single byte and within the
        Zero Page memory range of 0-255. The value in register Y is written to
        the memory location without any modification.

        Assembly example:
        ```
        STY nn
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 3 cycles to complete.
        """
        self._write_byte(self._fetch_byte(), self.reg_y)

    def _ins_sty_zpx(self) -> None:
        """
        STY (0x94) - Store Y Register, Zero Page, X.

        Store the value in register Y at the memory location that is stored
        after the opcode and increased with the value in register X. The memory
        location is a single byte and within the Zero Page memory range of
        0-255. The value in register X is added to the memory location before
        the value is read. The value in register X is used to point to the
        memory location of the value to be read. The memory location is a single
        byte and within the Zero Page memory range of 0-255. The value in
        register X is added to the memory location before the value is read. The
        value in register X is used to point to the memory location of the value
        to be read. The value in register X is added to the memory location
        before the value is read. The value in register X is used to point to
        the memory location of the value to be read.

        Assembly example:
        ```
        STY (nn),X
        ```

        Affected flags:
        - None

        The instruction costs 2 bytes and 5 cycles to complete.
        """
        self._write_byte(
            (self._fetch_byte() + self._read_register_x()) & 0xFF, self.reg_y
        )

    def _ins_sty_abs(self) -> None:
        """
        STY (0x8C) - Store Y Register, Absolute.

        Store the value in register Y at the memory location that is stored
        after the opcode. The memory location are two bytes and can address any
        memory location. The value in register Y is written to the memory
        location without any modification.

        Assembly example:
        ```
        STY nnnn
        ```

        Affected flags:
        - None

        The instruction costs 3 bytes and 4 cycles to complete.
        """
        self._write_byte(self._fetch_word(), self.reg_y)

    def _ins_tax_imp(self) -> None:
        """
        TAX (0xAA) - Transfer Accumulator to X, Implied.

        Transfer the value stored in the accumulator directly into register X and
        then evaluate register X for flags Zero and Negative.

        Assembly example:
        ```
        TAX
        ```

        Affected flags:
        - Zero Flag: Set if X = 0
        - Negative Flag: Set if bit 7 of X is set

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.reg_x = self._read_register_a()
        self._evaluate_flags_nz(self.reg_x)

    def _ins_tay_imp(self) -> None:
        """
        TAY (0xA8) - Transfer Accumulator to Y, Implied.

        Transfer the value stored in the accumulator directly into register Y and
        then evaluate register Y for flags Zero and Negative.

        Assembly example:
        ```
        TAY
        ```

        Affected flags:
        - Zero Flag: Set if Y = 0
        - Negative Flag: Set if bit 7 of Y is set

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.reg_y = self._read_register_a()
        self._evaluate_flags_nz(self.reg_y)

    def _ins_tsx_imp(self) -> None:
        """
        TSX (0xBA) - Transfer Stack Pointer to X, Implied.

        Transfer the value stored in the stack pointer directly into register X and
        then evaluate register X for flags Zero and Negative.

        Assembly example:
        ```
        TSX
        ```

        Affected flags:
        - Zero Flag: Set if X = 0
        - Negative Flag: Set if bit 7 of X is set

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.reg_x = self.stack_pointer & 0xFF
        self._evaluate_flags_nz(self.reg_x)
        self.cycles += 1

    def _ins_txa_imp(self) -> None:
        """
        TXA (0x8A) - Transfer X Register to Accumulator, Implied.

        Transfer the value stored in register X directly into the accumulator and
        then evaluate the accumulator for flags Zero and Negative.

        Assembly example:
        ```
        TXA
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.reg_a = self._read_register_x()
        self._evaluate_flags_nz(self.reg_a)

    def _ins_txs_imp(self) -> None:
        """
        TXS (0x9A) - Transfer Register X to Stack Pointer, Implied.

        Transfer the value stored in register X directly into the stack pointer.
        The stack pointer is set to 0x01XX where XX is the value of register X,
        keeping the stack in page 1 (0x0100-0x01FF).

        Assembly example:
        ```
        TXS
        ```

        Affected flags:
        - None

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.stack_pointer = 0x0100 + (self.reg_x & 0xFF)
        self.cycles += 1

    def _ins_tya_imp(self) -> None:
        """
        TYA (0x98) - Transfer Y Register to Accumulator, Implied.

        Transfer the value stored in register Y directly into the accumulator and
        then evaluate the accumulator for flags Zero and Negative.

        Assembly example:
        ```
        TYA
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 1 byte and 2 cycles to complete.
        """
        self.reg_a = self._read_register_y()
        self._evaluate_flags_nz(self.reg_a)

    def _ins_pha_imp(self) -> None:
        """
        PHA (0x48) - Push Accumulator.

        Push the value of the Accumulator onto the stack. The value is stored
        at the memory location pointed to by the stack pointer. The stack
        pointer is then decremented by 1 to point to the next available slot
        on the stack.

        Assembly example:
        ```
        PHA
        ```

        Affected flags:
        - None

        The instruction costs 1 byte and 3 cycles to complete.
        """
        self.memory[self.stack_pointer] = self._read_register_a()
        self.stack_pointer = 0x0100 + ((self.stack_pointer - 1) & 0xFF)
        self.cycles += 1

    def _ins_php_imp(self) -> None:
        """
        PHP (0x08) - Push Processor Status.

        Push the current state of the processor status register onto the stack.
        All flags are encoded into a single byte and stored at the location
        pointed to by the stack pointer. The stack pointer is then decremented.

        Flag byte layout:
        Bit 7: Negative Flag (N)
        Bit 6: Overflow Flag (V)
        Bit 5: Unused, forced on
        Bit 4: Break flag, forced on
        Bit 3: Decimal Mode Flag (D)
        Bit 2: Interrupt Disable Flag (I)
        Bit 1: Zero Flag (Z)
        Bit 0: Carry Flag (C)

        Assembly example:
        ```
        PHP
        ```

        Affected flags:
        - None

        The instruction costs 1 byte and 3 cycles to complete.
        """
        flags = 0x30
        if self.flag_n:
            flags = flags | (1 << 7)
        if self.flag_v:
            flags = flags | (1 << 6)
        if self.flag_d:
            flags = flags | (1 << 3)
        if self.flag_i:
            flags = flags | (1 << 2)
        if self.flag_z:
            flags = flags | (1 << 1)
        if self.flag_c:
            flags = flags | (1 << 0)
        self.push(flags)
        self.cycles += 1

    def _ins_pla_imp(self) -> None:
        """
        PLA (0x68) - Pull Accumulator, Implied.

        Pull the value from the top of the stack directly into the accumulator and then evaluate the accumulator for flags Zero and Negative. The value is read from the memory location that is one byte higher than the current stack pointer. The stack pointer is then incremented by 1 to point to the next value on the stack. The value of the stack pointer is wrapped around to fit within the memory range (0-255). For example:
        - 0xFF + 0x01 => 0x00
        - 0x00 + 0x01 => 0x01

        Assembly example:
        ```
        PLA
        ```

        Affected flags:
        - Zero Flag: Set if A = 0
        - Negative Flag: Set if bit 7 of A is set

        The instruction costs 1 byte and 4 cycles to complete.

        TODO: Add check to not cross page
        """
        self.reg_a = self.pop()
        self._evaluate_flags_nz(self.reg_a)
        self.cycles += 2

    def _ins_plp_imp(self) -> None:
        """
        PLP (0x28) - Pull Processor Status.

        Pull the value from the top of the stack directly into the processor status register. The value is read from the memory location that is one byte higher than the current stack pointer. The stack pointer is then incremented by 1 to point to the next value on the stack. The value of the stack pointer is wrapped around to fit within the memory range (0-255). For example:
        - 0xFF + 0x01 => 0x00
        - 0x00 + 0x01 => 0x01

        Flag byte layout:
        Bit 7: Negative Flag (N)
        Bit 6: Overflow Flag (V)
        Bit 5: Unused
        Bit 4: Break flag
        Bit 3: Decimal Mode Flag (D)
        Bit 2: Interrupt Disable Flag (I)
        Bit 1: Zero Flag (Z)
        Bit 0: Carry Flag (C)

        Assembly example:
        ```
        PLP
        ```

        Affected flags:
        - All flags restored from the stack value

        The instruction costs 1 byte and 4 cycles to complete.
        """
        flags = self.pop()
        self.flag_n = bool(flags & (1 << 7))
        self.flag_v = bool(flags & (1 << 6))
        self.flag_d = bool(flags & (1 << 3))
        self.flag_i = bool(flags & (1 << 2))
        self.flag_z = bool(flags & (1 << 1))
        self.flag_c = bool(flags & (1 << 0))
        self.cycles += 2
