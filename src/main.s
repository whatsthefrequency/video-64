; Film player: 25 pictures a second in extended colour characters, sound in 4 bits, all from an EasyFlash cartridge.
;
; Memory  $0800 this program      $1580 drawing routines (made at the start)       $4000 set A: 6 x 64 shapes, screen at $4400
;         $5000 more routines     $8000 set B, in the RAM under the cartridge      $c000 4 pages of sound, one for each frame
;         $c800 jump tables of the routines
; Sound   timer A of CIA 2: an NMI every 126 cycles = 2 lines, 156 times a frame (NTSC: 130 and 131, 30 pictures a second), always at the same places on the screen. Samples with
;         bit 7 are special: there the beam is at the end of a band and shapes and backgrounds change, or at the end of the picture
; Picture a record in the cartridge: bank and address of the next one, flags, 156 bytes of sound, the characters that change
.setcpu "6502X"
.include "layout.inc"          ; from tools/layout.py: the numbers shared with the encoder
RING = $c000
JUMPS = $c800
SCREEN_A = $4400
SCREEN_B = $8400
MORE = $5000
SKIPS = $6a00
high = $5f00                    ; x / 16
ROUTINES = $1580
SETS = $8000 + TABLE            ; bank 0: where the sets are, 64 banks, 64 low, 64 high, then the same for the first picture
DD00_A = %10                    ; VIC at $4000, and at $8000: %01
BANK = $de00
LAST = HEARD - 1                ; the last sample of a frame
LAST_LINE = 252                 ; and where the beam is then

.zeropage
save2:  .res 1
savex:  .res 1
savey:  .res 1
frame:  .res 1
arm:    .res 1                  ; show the hidden set at the next picture
shown:  .res 1                  ; 0 = set A, 1 = set B
target: .res 1                  ; frame at which the next picture is due
late:   .res 1
s:      .res 2                  ; the stream of the picture
d:      .res 2
rec:    .res 3                  ; low, high, bank
src:    .res 2                  ; the set that is being prepared
sbank:  .res 1
chunk:  .res 1
set:    .res 1
sects:  .res 1
page:   .res 1                  ; where in the ring the next sound goes
t:      .res 4
first:  .res 3                  ; the first picture of the set that is being prepared: low, high, bank
pend:   .res 1                  ; the number of that set
cur:    .res 1                  ; and of the one that is shown
since:  .res 1                  ; pictures since it came
held:   .res 1                  ; what is pressed: 4 = left, 8 = right, 16 = fire
frozen: .res 1
video:  .res 1                  ; 1 = not just playing: see video.s
aud:    .res 3                  ; the picture whose sound is played, fast: low, high, bank
back:   .res 1                  ; 1 = backwards
step:   .res 1
idx:    .res 1
base:   .res 1
pg:     .res 1
count:  .res 1
undone: .res 1                  ; the next set has not been begun
hush:   .res 1                  ; how much of the ring is silent: 0-2 pairs of pages
logp:   .res 2
mask:   .res 1
nmi:    .res 32                 ; the code from nmi_rom
draw:   .res 40                 ; and draw_rom

save = nmi + nmi_save - nmi_rom
ptr = nmi + nmi_ptr - nmi_rom
next = draw + draw_next - draw_rom
check = draw
jump = draw + draw_jump - draw_rom

.code
        jmp start

; ---- sound, and what happens at special samples
nmi_rom:
        sta z:save
nmi_ptr = * + 1
        lda RING
        bmi nmi_special
        sta $d418
        inc z:ptr
nmi_save = * + 1                ; A waits here
        lda #0
        jmp $dd0c               ; there is an RTI, and the 6510 also reads the byte after it: that clears the interrupt
nmi_special:
nmi_jump = * + 1
        jmp AFTER
nmi_end:
special = nmi + nmi_jump - nmi_rom

.macro bands name, d018, follow
        .local slide, branch
name:   and #$0f                ; two lines before the last one of this band
        sta $d418
        stx savex
        sty savey
        lda z:save
        sta save2
        inc z:ptr
        lda #<follow
        sta z:special
        lda #>follow
        sta z:special + 1
        lda #SYNC               ; take away the uneven start: 0-7 cycles
        sec
        sbc $dd04
        and #7                  ; (always so, but not when RESTORE is pressed)
        sta branch + 1
branch: bpl slide
slide:  .byte $c9,$c9,$c9,$c9,$c9,$c9,$c5,$ea
        .assert >(branch + 2) = >(slide + 7), error, "slide crosses a page"
        ldx #WAIT
:       dex
        bne :-
        PAD
        ldy #0
        lda (ptr),y             ; the sample of the last line itself
        sta $d418
        inc z:ptr
        bit $dd0d
        lda #d018
        .ident(.concat(.string(name), "_0")) = * + 1
        ldx #0
        .ident(.concat(.string(name), "_1")) = * + 1
        ldy #0
        sta $d018               ; from the right side of the picture to the left side of the next line. The shapes first: the VIC is ahead with those
        stx $d021
        sty $d022
        .ident(.concat(.string(name), "_2")) = * + 1
        lda #0
        sta $d023
        .ident(.concat(.string(name), "_3")) = * + 1
        lda #0
        sta $d024
        ldx savex
        ldy savey
        lda save2
        rti
.endmacro
; the empty places for exact timing: where the clock starts on its line, and when shapes and colours change
.macro PHASE
        .repeat 4
        pha
        pla
        .endrepeat
        .repeat 6
        nop
        .endrepeat
.endmacro
SYNC = 58 + PERIOD - 126
WAIT = 10
.macro PAD
        bit $ea
.if NTSC
        nop                     ; two lines are 4 cycles longer, and the picture begins later on them: 6 to 9 is right
        nop
        nop
        nop
.endif
.endmacro
        .align 256
        bands a1, $10 | SLOT_1 << 1, a2
        bands a2, $10 | SLOT_2 << 1, a3
        .align 256
        bands a3, $10 | SLOT_3 << 1, a4
        bands a4, $10 | SLOT_4 << 1, a5
        .align 256
        bands a5, $10 | SLOT_5 << 1, AFTER
        bands b1, $10 | SLOT_1 << 1, b2
        .align 256
        bands b2, $10 | SLOT_2 << 1, b3
        bands b3, $10 | SLOT_3 << 1, b4
        .align 256
        bands b4, $10 | SLOT_4 << 1, b5
        bands b5, $10 | SLOT_5 << 1, AFTER

.if NTSC
; Two lines before the end of the picture. The time after the next sample is a line longer, as the lines are an odd number: then the
; sound is at the same places in every frame
stretch:
        and #$0f
        sta $d418
        lda $d012
        cmp #LAST_LINE - 2
        bcc early               ; (as below)
        lda #<(PERIOD * 3 / 2 - 1)
        sta $dd04
        inc z:ptr
        lda #<tick
        sta z:special
        lda #>tick
        sta z:special + 1
        lda z:save
        jmp $dd0c
AFTER = stretch
.else
AFTER = tick
.endif

; the end of the picture. The RESTORE key makes an NMI too, or hides one: here the sound finds its place on the screen again
early:  lda z:save
        jmp $dd0c
tick:   and #$0f
        sta $d418
        lda $d012
        sec
        sbc #LAST_LINE
        bcc early
        lsr                     ; 0, or 1 if the beam is two lines too far
        sta ptr
        lda z:save
        sta save2
.if NTSC
        lda #<(PERIOD - 1)      ; the longer time has begun, the next ones are as before
        sta $dd04
.endif
        bit $dd0d
        lda ptr + 1
        eor #1                  ; page 0 1 2 3
        lsr
        bcs :+
        eor #1
:       rol
        sta ptr + 1
        inc frame
        lda frame
        lsr
        bcs same
        lda arm
        beq same
        dec arm
        lda shown
        eor #1
        sta shown
        lda $dd00
        eor #%11
        sta $dd00
same:   lda #$10
        sta $d018
        lda shown
        bne tick_b
        .repeat 4, i
        .ident(.sprintf("a0_%d", i)) = * + 1
        lda #0
        sta $d021 + i
        .endrepeat
        lda #<a1
        sta z:special
        lda #>a1
        sta z:special + 1
        lda save2
        rti
tick_b: .repeat 4, i
        .ident(.sprintf("b0_%d", i)) = * + 1
        lda #0
        sta $d021 + i
        .endrepeat
        lda #<b1
        sta z:special
        lda #>b1
        sta z:special + 1
        lda save2
        rti

; ---- the characters that change. A byte: 2 x (mask of 5 characters, +32 if colours follow too; 64 + n = n groups further on; 0 = end of a section)
draw_rom:
        tya
        bmi draw_fix
draw_next:
        lda (s),y
        iny
        sta z:jump + 1
draw_jump:
        jmp (JUMPS)
draw_fix:
        and #$7f
        tay
        lda s
        eor #$80
        sta s
        bmi draw_next
        inc s + 1
        bne draw_next
draw_end:
section:
        inc jump + 2            ; on to the next 255 characters
        ldx #0
        dec sects
        beq :+
        jmp check
:       rts

; ---- the film
start:  sei
        lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #$0b
        sta $d011
        lda #0
        sta $d020
        sta $d021
        sta $d015
        ldx #$fd
:       sta $02,x
        dex
        bne :-
        ldx #nmi_end - nmi_rom - 1
:       lda nmi_rom,x
        sta nmi,x
        dex
        bpl :-
        ldx #draw_end - draw_rom - 1
:       lda draw_rom,x
        sta draw,x
        dex
        bpl :-
        ldx #$18                ; SID: steady voices, they make the samples louder on newer chips
        lda #0
:       sta $d400,x
        dex
        bpl :-
        ldx #14
:       lda #$ff
        sta $d406,x
        sta $d402,x
        sta $d403,x
        lda #$49
        sta $d404,x
        txa
        sec
        sbc #7
        tax
        bpl :-
        ldx #0                  ; the parts that run only once
        stx BANK
:       .repeat ONCE_PAGES, i
        lda $8000 + ONCE + 256 * i,x
        sta $7200 + 256 * i,x
        .endrepeat
        .repeat VIDEO_PAGES, i  ; and what rewinds. It stays there
        lda $8000 + VIDEO + 256 * i,x
        sta video_code + 256 * i,x
        .endrepeat
        inx
        beq :+
        jmp :-
:
        jsr blank
        jsr make
        lda #<nmi
        sta $0318
        lda #>nmi
        sta $0319
        lda #1                  ; set B counts as shown, so A is made first
        sta shown
        lda $dd00
        and #%11111100
        ora #DD00_A ^ %11
        sta $dd00
        lda $dd02
        ora #%11
        sta $dd02
        lda #<LOG
        sta logp
        lda #>LOG
        sta logp + 1
        lda SETS + $c0
        sta rec + 2
        lda SETS + $c1
        sta rec
        lda SETS + $c2
        sta rec + 1
        lda #>RING
        sta page
        lda rec + 2
        sta BANK
        jsr sound               ; of picture 0
        jsr begin_set
        jsr finish
        inc arm
        lda #$ff
        sta frame               ; the first tick makes it 0
        lda #>RING + 3
        sta ptr + 1
        lda #$04
        sta $d016
        jsr go                  ; from here the sound runs

picture:                        ; ---- one picture. Its record is rec
        lda frame               ; wait until it is time
        sec
        sbc target
        bmi picture
        beq now
        inc late
now:    lda rec + 2
        sta BANK
        lda rec                 ; the characters that change: s ends with $00 or $80 and the rest is in y, then the 6510 seldom crosses a page
        clc
        adc #PICTURE_BYTES
        tax
        and #$80
        sta s
        lda rec + 1
        adc #0
        sta s + 1
        txa
        and #$7f
        sta t
        ldy #3
        lax (rec),y             ; x: does it show a new set?
        dey
        lda (rec),y             ; on to the next record
        pha
        dey
        lda (rec),y
        pha
        dey
        lda (rec),y
        sta rec + 2
        pla
        sta rec
        pla
        sta rec + 1
        txa
        bne flip
        lda #4
        sta sects
        lda shown
        asl
        asl
        ora #>JUMPS
        sta jump + 2
        ldx #0
        ldy t
        jsr next
        inc since
        bne drawn
        dec since
        bne drawn
flip:   lda arm                 ; (it has always happened by now, or the preparing was late)
        bne flip
        jsr colours
        lda pend
        sta cur
        lda #0
        sta since
        lda held                ; on the way back or forward the next set is another one
        and #12
        sta undone
        bne drawn
        jsr begin_set
drawn:  jsr buttons
        beq play
        jmp not_playing
play:   lda rec + 2
        sta BANK
        jsr sound               ; of the next picture
        lda target
        clc
        adc #2
        sta target
        ldy #3
        lda (rec),y             ; does the next one show a new set?
        beq work
        jsr finish              ; then it must be ready
        inc arm
work:   lda chunk
        cmp #CHUNKS
        beq done
        lda target              ; prepare until the next picture. A piece may end a little after it is due: nothing is lost
        clc
        sbc frame               ; target - frame - 1: 1 or 0 frames left after this one
        bmi done
        bne :+
        lda ptr
        cmp #HEARD - 18
        bcs done
:       jsr prepare
        jmp work
done:   lda target              ; how much time was left
        clc
        sbc frame
        beq :+
        bmi @late
        lda #100                ; a whole frame more (156, but this must fit in a byte)
:       clc
        adc #LAST
        sec
        sbc ptr
        bne :+
@late:  lda #0
:       ldy logp + 1            ; the first 1536 pictures
        cpy #>LOG_END
        beq :+
        ldy #0
        sta (logp),y
        inc logp
        bne :+
        inc logp + 1
:       jmp picture

colours:                        ; ---- of a whole new picture, straight from the cartridge, ahead of the beam
        lda sbank
        sta BANK
        .repeat 4, b            ; rows 0-6, 7-12, 13-18, 19-24
        ldx #34
:       .repeat 7, i
        .if b * 6 + i + (b > 0) < 25 && (b = 0 || i < 6)
.ident(.sprintf("row%d", b * 6 + i + (b > 0))):
        lda $8000,x
        sta a:$d802 + 40 * (b * 6 + i + (b > 0)),x
        .endif
        .endrepeat
        dex
        bpl :-
        .endrepeat
        rts
row_lo: .repeat 25, r
        .byte .lobyte(.ident(.sprintf("row%d", r)) + 1)
        .endrepeat
row_hi: .repeat 25, r
        .byte .hibyte(.ident(.sprintf("row%d", r)) + 1)
        .endrepeat

sound:                          ; ---- the bytes after the head -> two pages of the ring
        lda rec
        clc
        adc #HEAD
        sta s
        lda rec + 1
        adc #0
        sta s + 1
sound_at: lda page
        .repeat 6, i
        sta .ident(.sprintf("low%d", i)) + 2
        .endrepeat
        sta sound_f1 + 2
        sta sound_f2 + 2
        clc
        adc #1
        .repeat 6, i
        sta .ident(.sprintf("top%d", i)) + 2
        .endrepeat
        sta sound_f3 + 2
        sta sound_f4 + 2
        adc #1
        and #3
        ora #>RING
        sta page
        ldy #0                  ; from the front: if this is late, the samples that come first are ready first
sound_more:  .repeat 6, i
        lax (s),y
        and #$0f
.ident(.sprintf("low%d", i)):
        sta RING,y
        lda high,x
.ident(.sprintf("top%d", i)):
        sta RING,y
        iny
        .endrepeat
        cpy #SAMPLES
        bne sound_more
        ldx #5 + NTSC
sound_flag:  ldy special_at,x
sound_f1:    lda RING,y
        ora #$80
sound_f2:    sta RING,y
sound_f3:    lda RING,y
        ora #$80
sound_f4:    sta RING,y
        dex
        bpl sound_flag
        rts
special_at: .byte FIRST + 4 * EDGE_1, FIRST + 4 * EDGE_2, FIRST + 4 * EDGE_3, FIRST + 4 * EDGE_4, FIRST + 4 * EDGE_5, LAST
.if NTSC
        .byte LAST - 1
.endif

begin_set:                      ; ---- the next set, to be prepared in the dark
        lda #0
        sta BANK
        sta chunk
        ldx set
        lda SETS,x
        bpl :+
        ldx #0                  ; after the last one comes the first
        lda SETS
:       sta sbank
        lda SETS + 64,x
        sta src
        lda SETS + 128,x
        sta src + 1
        stx pend
        inx
        stx set
        lda sbank
        sta BANK
        ldy #23                 ; the backgrounds go straight into the code
        ldx #23
        lda shown
        bne :+
        ldx #47
:       lda patch_lo,x
        sta d
        lda patch_hi,x
        sta d + 1
        lda (src),y
        sta (d),y
        dex
        dey
        bpl :-
        ldy #26
:       lda (src),y
        sta a:first - 24,y
        dey
        cpy #23
        bne :-
        lda #27
ahead:  clc
        adc src
        sta src
        bcc :+
        inc src + 1
:       rts

finish: lda chunk               ; ---- all that is left of it
        cmp #CHUNKS
        beq :+
        jsr prepare
        jmp finish
:       rts

prepare:                        ; ---- one more piece of it: 126 bytes of shapes or a row of codes
        ldx chunk
        lda sbank
        sta BANK
        cpx #49
        bcs @rows
        lda to_lo,x
        sta d
        lda to_hi,x
        ldy shown
        bne :+
        eor #$c0
:       sta d + 1
        lda to_n,x
        sta t
        ldy #0
:       .repeat 7
        lda (src),y
        sta (d),y
        iny
        .endrepeat
        cpy t
        bne :-
        inc chunk
        tya
        jmp ahead
@rows:  inc chunk               ; the last piece: tell "colours" where they are
        ldx #0
:       lda row_lo,x
        sta d
        lda row_hi,x
        sta d + 1
        ldy #0
        lda src
        sta (d),y
        iny
        lda src + 1
        sta (d),y
        lda #35
        jsr ahead
        inx
        cpx #25
        bne :-
        rts

patch_lo:                       ; backgrounds of set A, then B. Less their number, which is in y
        .repeat 24, i
        .byte .lobyte(.ident(.sprintf("a%d_%d", i / 4, i & 3)) - i)
        .endrepeat
        .repeat 24, i
        .byte .lobyte(.ident(.sprintf("b%d_%d", i / 4, i & 3)) - i)
        .endrepeat
patch_hi:
        .repeat 24, i
        .byte .hibyte(.ident(.sprintf("a%d_%d", i / 4, i & 3)) - i)
        .endrepeat
        .repeat 24, i
        .byte .hibyte(.ident(.sprintf("b%d_%d", i / 4, i & 3)) - i)
        .endrepeat
.macro places byte
        .repeat 6, b
        .repeat 4, i
        .byte .lobyte(($4008 + $800 * .ident(.sprintf("SLOT_%d", b)) + 126 * i) >> byte)
        .endrepeat
        .endrepeat
        .repeat 25, r
        .byte .lobyte((SCREEN_A + 2 + 40 * r) >> byte)
        .endrepeat
.endmacro
to_lo:  places 0
to_hi:  places 8
to_n:   .res 24, 126
        .res 25, 35
CHUNKS = 50

.segment "ONCE"
go:     ; ---- start the sound's clock at an exact place on the screen. First here, as its loops must not cross a page: that takes a cycle more
        lda #99
:       cmp $d012
        bne :-
        lda #100
:       cmp $d012
        bne :-
        ldy #101                ; somewhere in the first 7 cycles of line 100. Look again a cycle sooner than a line takes: a bit earlier on each line
        ldx #12
        nop
@look:  jsr wait45
.if NTSC
        nop                     ; its lines are 2 cycles longer
.endif
        nop
        nop
        cpy $d012
        bne @found
        iny
        dex
        bne @look
@found: jsr wait45
.if NTSC
        nop
.endif
        pha
        pla
        nop
        nop
        nop
        dex
        bne @found
        lda #$40                ; RTI
        sta $dd0c
        lda #<(PERIOD - 1)
        sta $dd04
        lda #>(PERIOD - 1)
        sta $dd05
        PHASE
        lda #START_AT
        sta ptr
        lda #$11
        sta $dd0e
        lda #$81
        sta $dd0d
        lda #$5b
        sta $d011
        rts
wait45: .repeat 3               ; 45 cycles with the call
        pha
        pla
        .endrepeat
        .repeat 6
        nop
        .endrepeat
        rts
.assert >go = >*, lderror, "go crosses a page"
blank:                          ; ---- black screens, and shape 0 solid in all 12 sets of shapes
        ldx #0
        txa
:       .repeat 4, i
        sta SCREEN_A + 256 * i,x
        sta SCREEN_B + 256 * i,x
        sta $d800 + 256 * i,x
        .endrepeat
        lda #8
        .repeat 4, i
        sta RING + 256 * i,x
        .endrepeat
        lda #0
        inx
        bne :-
        lda #$88
        .repeat 4, i
        sta RING + 256 * i + LAST
.if NTSC
        sta RING + 256 * i + LAST - 1
.endif
        .endrepeat
        ldx #7
        lda #$ff
:       .repeat 6, b
        sta $4000 + $800 * .ident(.sprintf("SLOT_%d", b)),x
        sta $8000 + $800 * .ident(.sprintf("SLOT_%d", b)),x
        .endrepeat
        dex
        bpl :-
        ldx #0
:       txa
        lsr
        lsr
        lsr
        lsr
        sta high,x
        lda #$88
        sta SILENT,x
        lda pictures,x          ; the sprites, for the other screen too
        sta pictures + $4000,x
        lda pictures + $100,x
        sta pictures + $4100,x
        lda pictures + $200,x
        sta pictures + $4200,x
        inx
        bne :-
        stx frozen
        stx video
        stx held
        stx hush
        inx
        rts

make:   ; ---- the drawing routines: for each screen, section, kind and mask   lda (s),y  iny  sta place,x  ...  x + 5, back
        lda #<SKIPS             ; txa, axs #-5n, jmp check: 51 times
        sta d
        lda #>SKIPS
        sta d + 1
        ldx #0
        stx t
:       lda t
        ldy #<check
        jsr ending
        lda t
        sec
        sbc #5
        sta t
        inx
        cpx #51
        bne :-
        lda #<ROUTINES
        sta d
        lda #>ROUTINES
        sta d + 1
        lda #>JUMPS
        sta s + 1
        lda #0
        sta s
@table: lda s + 1               ; t, t+1: first place on the screen; t+2, t+3: in the colours
        and #3
        tax
        lda s + 1
        cmp #>JUMPS + 6         ; the last two tables: the first memory is full
        bne :+
        lda #<MORE
        sta d
        lda #>MORE
        sta d + 1
:       txa
        eor #$ff                ; 2 + 255 x section
        clc
        adc #3
        sta t
        sta t + 2
        txa
        cpx #3
        bcc :+
        sbc #1                  ; 2 + 765 = $2ff
:       pha
        clc
        adc #>$d800
        sta t + 3
        pla
        ldx s + 1
        cpx #>JUMPS + 4
        bcc :+
        ora #$c0
:       eor #>SCREEN_A
        sta t + 1
        ldy #0                  ; 0: end of the section
        lda #<section
        sta (s),y
        iny
        lda #>section
        sta (s),y
        ldx #1
@one:   cpx #32
        beq @skip
        cpx #64
        bcs @on
        txa
        asl
        tay
        lda d
        sta (s),y
        iny
        lda d + 1
        sta (s),y
        stx mask
        lda #0
        sta save                ; which of the five
@bit:   lsr mask
        bcc @not
        lda t
        ldy t + 1
        jsr store
        cpx #32
        bcc @not
        lda t + 2
        ldy t + 3
        jsr store
@not:   inc save
        lda save
        cmp #5
        bne @bit
        lda #<-5
        ldy #<next
        jsr ending
@skip:  inx
        jmp @one
@on:    lda #<SKIPS             ; 64 + n: n groups further on. The same for all sections
        sta savex
        lda #>SKIPS
        sta savey
        ldy #128
:       lda savex
        sta (s),y
        iny
        clc
        adc #6
        sta savex
        lda savey
        sta (s),y
        adc #0
        sta savey
        iny
        cpy #128 + 102
        bne :-
        inc s + 1
        lda s + 1
        cmp #>JUMPS + 8
        beq :+
        jmp @table
:       rts
ending: sta savex               ; txa  axs #a  jmp y (both places are in the zero page)
        sty savey
        lda #$8a
        jsr emit
        lda #$cb
        jsr emit
        lda savex
        jsr emit
        lda #$4c
        jsr emit
        lda savey
        jsr emit
        lda #0
        beq emit
store:  sta savex               ; lda (s),y  iny  sta a+save, y  ,x
        sty savey
        lda #$b1
        jsr emit
        lda #<s
        jsr emit
        lda #$c8
        jsr emit
        lda #$9d
        jsr emit
        lda savex
        clc
        adc save
        jsr emit
        lda savey
        adc #0
emit:   ldy #0
        sta (d),y
        inc d
        bne :+
        inc d + 1
:       rts

.code
.include "video.s"
