; Boot code. EasyFlash powers up in Ultimax mode with bank 0 of the $A000 chip
; at $E000, so the reset vector comes from here. 8 KB image, ends at $FFFF.
.include "layout.inc"
.segment "BOOT"
reset:  sei
        ldx #$ff
        txs
        cld
        lda #8
        sta $d016               ; keeps the VIC refreshing RAM
        lda #0
        sta $d011
wait:   dex                     ; give RAM and the CIAs time to come up
        bne wait
        ldx #stub_end-stub-1    ; continue from RAM: switching mode unmaps this ROM
copy:   lda stub,x
        sta $0100,x
        dex
        bpl copy
        jmp $0100

stub:   lda #$37                ; order matters: port value, then direction
        sta $01
        lda #$2f
        sta $00
        lda #$87                ; 16K mode, LED on
        sta $de02
        lda #0
        sta $de00
        jsr $ff84               ; KERNAL: init I/O
        lda #0                  ; clear zero page and $0200-$03ff like RAMTAS, minus its slow RAM test
        tay
clr:    sta $0002,y
        sta $0200,y
        sta $0300,y
        iny
        bne clr
        lda #4
        sta $0288               ; screen page for the KERNAL editor
        jsr $ff8a               ; default vectors
        jsr $ff81               ; screen editor + VIC
        ldy #0                  ; program: 3.5 KB from bank 0 -> $0800
        ldx #>ONCE
        jsr $0100+cp-stub
        jmp $0800
cp:
src:    lda $8000,y
dst:    sta $0800,y
        iny
        bne cp
        inc $0100+src-stub+2
        inc $0100+dst-stub+2
        dex
        bne cp
        rts
stub_end:
.assert stub_end - stub < 160, error, "stub would reach the stack"

.segment "VECTORS"
        .word reset, reset, reset
