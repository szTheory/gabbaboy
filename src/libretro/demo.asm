; SPDX-License-Identifier: MIT
; Original GabbaBoy demo. Any standard button inverts the checkerboard,
; enables a square tone and increments the first byte of battery RAM.
SECTION "Entry", ROM0[$0100]
    jp Start
    ds $0150 - @, 0

SECTION "Demo", ROM0[$0150]
Start:
    di
    xor a
    ldh [$FF40], a            ; LCD off for pattern upload
    ld hl, $8000              ; Tile zero fills the zero-initialized map.
    ld b, 4
.Pattern:
    ld a, $F0
    ld [hli], a
    xor a
    ld [hli], a
    ld a, $0F
    ld [hli], a
    xor a
    ld [hli], a
    dec b
    jr nz, .Pattern

    ld a, $E4
    ldh [$FF47], a
    ld a, $91
    ldh [$FF40], a
    ld a, $0A
    ld [$0000], a             ; Enable MBC1 cartridge RAM.

    ld a, $80
    ldh [$FF26], a
    ld a, $55
    ldh [$FF24], a
    ld a, $22
    ldh [$FF25], a            ; Channel 2 to both speakers.
    ld a, $80
    ldh [$FF16], a
    ld a, $A0
    ldh [$FF17], a
    ld a, $60
    ldh [$FF18], a
    ld a, $C6
    ldh [$FF19], a            ; A short startup tone.

.Poll:
    call AnyButton
    jr z, .Poll
    call VBlank
    ld a, $E1
    ldh [$FF47], a
    ld a, $A0
    ldh [$FF17], a
    ld a, $86
    ldh [$FF19], a            ; Tone is sustained while held.
    ld hl, $A000
    inc [hl]

.Release:
    call AnyButton
    jr nz, .Release
    call VBlank
    ld a, $E4
    ldh [$FF47], a
    xor a
    ldh [$FF17], a
    jr .Poll

; Return Z if both active-low JOYP rows have no pressed buttons.
AnyButton:
    ld a, $10
    ldh [$FF00], a
    ldh a, [$FF00]
    and $0F
    cp $0F
    jr nz, .Return
    ld a, $20
    ldh [$FF00], a
    ldh a, [$FF00]
    and $0F
    cp $0F
.Return:
    ret

VBlank:
    ldh a, [$FF44]
    cp $90
    jr c, VBlank
    ret
