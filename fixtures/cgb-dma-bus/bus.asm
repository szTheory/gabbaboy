; Original GabbaBoy CGB OAM DMA bus guest (MIT; see LICENSE.txt).
; One source, two builds: rgbfix -c gives $0143 = $80 (bus-cgb.gb), plain rgbfix leaves $0143 = $00
; (bus-dmg-header.gb, compatibility mode on the CGB profile). Both builds expect the same results on
; the CGB profile. On the DMG profile the sprite copy blocks every bus, so the first transfer never
; returns: the guest runs into the trap at $0038. Expectations come from the hardware captures and
; documentation (manifest.json "protocol"), never from an emulator run.
;
; Result bytes in work RAM:
;   C000 = $A5 pass, $EE fail    C001 = run kind: 1 CGB mode, 2 compat, 3 DMG profile
;   C002.. one byte per cell: $01 pass, $FF fail, $00 not run.
;
; Cells (result bytes C002..C00A):
;   C002 (1) the usual wait loop, run from ROM with the stack in WRAM and a WRAM source, returns
;   C003 (2) all 160 OAM bytes equal the shadow page that was copied
;   C004 (3) a small background map copies correctly after the return
;   C005 (4) the trap at $0038 was never reached
;   C006 (5) from ROM during a WRAM source: a WRAM read gives a source byte, a WRAM write is lost
;   C007 (6) from ROM during a WRAM source: a cartridge RAM write and a ROM bank switch both land
;   C008 (7) from HRAM during a ROM source with page bit 4 clear: $Dxxx reaches $Cxxx
;   C009 (8) FE00 and FEA0 read $FF during a transfer
;   C00A (9) during a VRAM source: WRAM is normal and a VRAM read gives a source byte
; Which of the 160 bytes a conflicting read sees is not pinned: the source pages for cells 5 and 9
; hold $20+i, and any value in $20..$BF passes.

DEF rLCDC       EQU $FF40
DEF rLY         EQU $FF44
DEF rDMA        EQU $FF46
DEF rIE         EQU $FFFF

DEF RESULT_PASS EQU $A5
DEF RESULT_FAIL EQU $EE
DEF CELL_PASS   EQU $01
DEF CELL_FAIL   EQU $FF

DEF R_VERDICT   EQU $C000
DEF R_KIND      EQU $C001
DEF R_LOOP      EQU $C002
DEF R_OAM       EQU $C003
DEF R_MAP       EQU $C004
DEF R_TRAP      EQU $C005
DEF R_WRAM      EQU $C006
DEF R_CART      EQU $C007
DEF R_A12       EQU $C008
DEF R_OAMLOCK   EQU $C009
DEF R_VRAM      EQU $C00A
DEF wSp         EQU $C010   ; SP after the first transfer returned

DEF SHADOW      EQU $C100   ; cells 1 and 2: byte i = $11 + 3i (all distinct)
DEF SOURCE      EQU $C200   ; cells 5, 6 and 8: byte i = $20 + i
DEF PROBE       EQU $C300   ; work RAM probes outside every source page
DEF LOW_C       EQU $C410   ; cell 7: bank 0 work RAM ...
DEF LOW_D       EQU $D410   ; ... and the switchable bank it is aliased from
DEF BANK_MARK   EQU $7FFF   ; $B1 with ROM bank 1 mapped, $B0 with bank 0
DEF STACK_TOP   EQU $DFFF

DEF hEntryA     EQU $FF80   ; A at entry ($11 on the CGB profile)
DEF hCell       EQU $FF81   ; low byte of the running cell's result address, for the trap
DEF hBad        EQU $FF82   ; non-zero once the running cell has a mismatch
DEF hSeen       EQU $FF83   ; FF83-FF84: bytes read while a transfer ran
DEF hRoutine    EQU $FF90   ; cell 7's code: only HRAM is reachable during a cartridge source

MACRO BeginCell             ; \1 = result address
    ld a, LOW(\1)
    ldh [hCell], a
    xor a
    ldh [hBad], a
ENDM

MACRO EndCell               ; \1 = result address
    ldh a, [hBad]
    and a
    ld a, CELL_PASS
    jr z, .store\@
    ld a, CELL_FAIL
.store\@:
    ld [\1], a
ENDM

MACRO CheckEq               ; fail the running cell unless A == \1
    cp \1
    call nz, MarkBad
ENDM

MACRO CheckSourceByte       ; fail the running cell unless A is in $20..$BF
    cp $20
    call c, MarkBad
    cp $C0
    call nc, MarkBad
ENDM

MACRO StartDma              ; A = source page; the NOPs put what follows well inside the transfer
    ldh [rDMA], a
    nop
    nop
    nop
    nop
ENDM

; A blocked ROM fetch reads $FF, which is RST $38: execution that lands here ran over a transfer.
SECTION "Trap38", ROM0[$0038]
    jp Trap

SECTION "Entry", ROM0[$0100]
    nop
    jp Start
    ds $0150 - @, $00

SECTION "Program", ROM0[$0150]
Start:
    di
    ldh [hEntryA], a
    xor a
    ldh [rIE], a
    ld sp, STACK_TOP
    ldh a, [rLCDC]            ; LCD off in VBlank, so only a transfer can lock memory
    bit 7, a
    jr z, .lcdOff
.vblank:
    ldh a, [rLY]
    cp 144
    jr c, .vblank
    xor a
    ldh [rLCDC], a
.lcdOff:
    ld hl, R_VERDICT
    ld b, $20
    xor a
.clearResults:
    ld [hl+], a
    dec b
    jr nz, .clearResults

    ld a, [$0143]             ; run kind: 1 CGB mode, 2 compatibility mode, 3 DMG profile
    cp $80
    ld b, 1
    jr z, .headerKnown
    ld b, 2
.headerKnown:
    ldh a, [hEntryA]
    cp $11
    jr z, .profileKnown
    ld b, 3
.profileKnown:
    ld a, b
    ld [R_KIND], a

    ld hl, HramTransfer       ; install cell 7's routine
    ld de, hRoutine
    ld b, HramTransferEnd - HramTransfer
.copyRoutine:
    ld a, [hl+]
    ld [de], a
    inc de
    dec b
    jr nz, .copyRoutine

    ld hl, SHADOW
    ld b, 160
    ld a, $11
.fillShadow:
    ld [hl+], a
    add a, 3
    dec b
    jr nz, .fillShadow
    ld hl, SOURCE
    ld a, $20
    call Fill160
    ld hl, $FE00              ; so a transfer that did nothing cannot look like a match
    ld b, 160
    xor a
.clearOam:
    ld [hl+], a
    dec b
    jr nz, .clearOam

; --- cell 1
    BeginCell R_LOOP
    ld a, HIGH(SHADOW)
    call WaitLoopTransfer
    ld [wSp], sp
    ld a, [wSp]
    CheckEq LOW(STACK_TOP)
    ld a, [wSp + 1]
    CheckEq HIGH(STACK_TOP)
    EndCell R_LOOP

; --- cell 2
    BeginCell R_OAM
    ld hl, $FE00
    ld de, SHADOW
    ld b, 160
.compareOam:
    ld a, [de]
    inc de
    cp [hl]
    call nz, MarkBad
    inc hl
    dec b
    jr nz, .compareOam
    EndCell R_OAM

; --- cell 3
    BeginCell R_MAP
    ld hl, MapData
    ld de, $9800
    ld b, 32
.copyMap:
    ld a, [hl+]
    ld [de], a
    inc de
    dec b
    jr nz, .copyMap
    ld hl, MapData
    ld de, $9800
    ld b, 32
.compareMap:
    ld a, [de]
    inc de
    cp [hl]
    call nz, MarkBad
    inc hl
    dec b
    jr nz, .compareMap
    EndCell R_MAP

; --- cell 5
    BeginCell R_WRAM
    ld a, $E7
    ld [PROBE], a
    ld a, $E8
    ld [PROBE + 1], a
    ld a, HIGH(SOURCE)
    call WramProbeTransfer
    ldh a, [hSeen]
    CheckSourceByte
    ld a, [PROBE + 1]
    CheckEq $E8
    EndCell R_WRAM

; --- cell 6
    BeginCell R_CART
    ld a, $0A
    ld [$0000], a             ; cartridge RAM on
    xor a
    ld [$A000], a
    ld a, $01
    ld [$2000], a             ; ROM bank 1
    ld a, [BANK_MARK]
    CheckEq $B1
    ld a, HIGH(SOURCE)
    call CartWriteTransfer
    ld a, [$A000]
    CheckEq $5D
    ld a, [BANK_MARK]
    CheckEq $B0
    ld a, $01
    ld [$2000], a
    xor a
    ld [$0000], a
    EndCell R_CART

; --- cell 7
    BeginCell R_A12
    ld a, $C7
    ld [LOW_C], a
    ld a, $C8
    ld [LOW_C + 1], a
    ld a, $D7
    ld [LOW_D], a
    ld a, $D8
    ld [LOW_D + 1], a
    ld a, HIGH(RomSource)
    call hRoutine
    ldh a, [hSeen]
    CheckEq $C7               ; the read of D410 saw C410
    ld a, [LOW_C + 1]
    CheckEq $9A               ; the write to D411 landed in C411
    ld a, [LOW_D + 1]
    CheckEq $D8
    EndCell R_A12

; --- cell 8
    BeginCell R_OAMLOCK
    ld a, HIGH(SOURCE)
    call OamProbeTransfer
    ldh a, [hSeen]
    CheckEq $FF
    ldh a, [hSeen + 1]
    CheckEq $FF
    EndCell R_OAMLOCK

; --- cell 9
    BeginCell R_VRAM
    ld hl, $8000
    ld a, $20
    call Fill160
    ld a, $E9
    ld [$9000], a
    ld a, $E7
    ld [PROBE], a
    ld a, $E6
    ld [PROBE + 2], a
    ld a, $80
    call VramSourceTransfer
    ldh a, [hSeen]
    CheckEq $E7               ; work RAM reads normally
    ld a, [PROBE + 2]
    CheckEq $9B               ; and takes writes
    ldh a, [hSeen + 1]
    CheckSourceByte           ; a VRAM read sees the byte in flight
    EndCell R_VRAM

; --- cell 4: reaching this point means the trap was never taken.
    ld a, CELL_PASS
    ld [R_TRAP], a

; --- Verdict: pass only if all nine cells passed.
    ld d, RESULT_PASS
    ld hl, R_LOOP
    ld b, 9
.scan:
    ld a, [hl+]
    cp CELL_PASS
    jr z, .scanNext
    ld d, RESULT_FAIL
.scanNext:
    dec b
    jr nz, .scan
    ld a, d
    ld [R_VERDICT], a
Park:
    halt
    jr Park

Trap:
    di
    ld sp, STACK_TOP
    ld a, CELL_FAIL
    ld [R_TRAP], a
    ldh a, [hCell]
    ld l, a
    ld h, HIGH(R_VERDICT)
    ld [hl], CELL_FAIL
    ld a, RESULT_FAIL
    ld [R_VERDICT], a
    jr Park

MarkBad:                      ; preserves A and flags
    push af
    ld a, 1
    ldh [hBad], a
    pop af
    ret

Fill160:                      ; HL = destination, A = first byte; stores A+i for i in 0..159
    ld b, 160
.loop:
    ld [hl+], a
    inc a
    dec b
    jr nz, .loop
    ret

; The wait loop games run from HRAM on the original Game Boy, here run from ROM as some Color games
; do: the RET pops the stack in work RAM after the transfer has ended.
WaitLoopTransfer:             ; A = source page
    ldh [rDMA], a
    ld a, $28
.wait:
    dec a
    jr nz, .wait
    ret

; The routines below start a transfer, probe while it runs and wait it out. None touches the stack
; before the transfer is over.
WramProbeTransfer:
    StartDma
    ld a, [PROBE]
    ldh [hSeen], a
    ld a, $99
    ld [PROBE + 1], a
    jp WaitOut

CartWriteTransfer:
    StartDma
    ld a, $5D
    ld [$A000], a
    xor a
    ld [$2000], a             ; MBC5 maps bank 0 at 4000-7FFF
    jp WaitOut

OamProbeTransfer:
    StartDma
    ld a, [$FE00]
    ldh [hSeen], a
    ld a, [$FEA0]
    ldh [hSeen + 1], a
    jp WaitOut

VramSourceTransfer:
    StartDma
    ld a, [PROBE]
    ldh [hSeen], a
    ld a, $9B
    ld [PROBE + 2], a
    ld a, [$9000]
    ldh [hSeen + 1], a
    jp WaitOut

WaitOut:                      ; 192 M-cycles; a transfer takes 160
    ld a, $30
.wait:
    dec a
    jr nz, .wait
    ret

HramTransfer:                 ; copied to hRoutine; relative jumps only
    StartDma
    ld a, [LOW_D]
    ldh [hSeen], a
    ld a, $9A
    ld [LOW_D + 1], a
    ld a, $30
.wait:
    dec a
    jr nz, .wait
    ret
HramTransferEnd:

MapData:
FOR i, 32
    db LOW($40 + i * 5)
ENDR

; Page $20: a ROM source with page bit 4 clear.
SECTION "RomSource", ROM0[$2000]
RomSource:
FOR i, 160
    db LOW($60 + i)
ENDR

SECTION "BankMark0", ROM0[$3FFF]
    db $B0

SECTION "BankMark1", ROMX[$7FFF], BANK[1]
    db $B1
