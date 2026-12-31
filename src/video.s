; As on a video recorder. Space or fire: stop, and go on. Cursor keys or the stick, held: left = back, right = forward.
; Every set begins with a whole picture. So back and forward go from set to set, one in 4 pictures or so: about 5 times as fast as the film
SILENT = $6c00                  ; 256 x $88: the sound of a picture without sound
COARSE = 4                      ; so many pictures into a set, "back" goes to its beginning
SHAPE = (pictures - $4000) / 64 ; the VIC's number of the first sprite
WORD_X = 52
WORD_Y = 56
PAUSE = 0                       ; words, 3 sprites each
BACK = 3
FORWARD = 6

; -> what is pressed, in held. A new press of fire stops or goes on. Z = 0 if there is more to do than play
buttons:
        ldx #$ff                ; the stick in port 2
        stx $dc00
        lda $dc00
        eor #$ff
        and #%11100
        tay
        lda #$7f                ; space
        sta $dc00
        lda $dc01
        and #$10
        bne :+
        tya
        ora #16
        tay
:       lda #$fe                ; the cursor key, with a shift: left
        sta $dc00
        lda $dc01
        and #4
        bne pressed
        lda #$bd                ; both shifts: their rows are 7 and 4, and nothing else of use is there
        sta $dc00
        lda $dc01
        and #$90
        cmp #$90
        tya
        bcs :+
        ora #4 ^ 8
:       eor #8
        tay
pressed: stx $dc00
        tya
        eor held
        sty held
        and held
        and #16
        beq :+
        eor frozen
        sta frozen
:       tya
        and #12
        ora frozen
        ora video
        rts

.segment "ONCE"                 ; this part stays where it is
not_playing:
        lda held
        and #12
        bne seek
        lda frozen
        bne still
        sta video               ; on with the film
        sta $d015
        sta hush
        lda #4
        sta $d016
        jmp play

still:  ldx #PAUSE              ; ---- this picture once more
        ldy #$3f
        jsr word
        lda #4
        sta $d016
        jsr quiet
:       lda frame
        sec
        sbc target
        bmi :-
        jmp drawn

seek:   ldx cur                 ; ---- to the beginning of another set
        and #4
        beq @on
        lda since
        cmp #COARSE
        bcs @there
        dex
        bpl @there
        ldx #0                  ; no further back
        beq @there
@on:    inx
@there: stx set                 ; begin_set takes the first one after the last
        ldx #BACK
        lda held
        and #4
        bne :+
        ldx #FORWARD
:       ldy #$ff
        jsr word
        jsr begin_set
@time:  jsr quiet
@more:  jsr worn
        lda chunk
        cmp #CHUNKS
        beq @ready
        jsr prepare
        lda frame
        sec
        sbc target
        bmi @more
        bpl @time
@ready: ldx #2
:       lda first,x
        sta rec,x
        dex
        bpl :-
        inc arm
        jmp picture

; no sound for the next picture's time
quiet:  lda target
        clc
        adc #2
        sta target
        lda hush                ; after two of them there is no sound left to wipe out
        cmp #2
        bcs :+
        inc hush
        lda #<SILENT
        sta s
        lda #>SILENT
        sta s + 1
        jmp sound_at
:       lda page
        eor #2
        sta page
        rts

; x: which word, y: which sprites. They stay away from the lines where shapes and colours change, or those would be late
word:   sty $d015
        lda #1
        sta video
        txa
        clc
        adc #<SHAPE
        ldy #0
:       sta SCREEN_A + $3f8,y
        sta SCREEN_A + $3fb,y
        sta SCREEN_B + $3f8,y
        sta SCREEN_B + $3fb,y
        adc #1
        iny
        cpy #3
        bne :-
        lda #<(SHAPE + 9)
        sta SCREEN_A + $3fe
        sta SCREEN_A + $3ff
        sta SCREEN_B + $3fe
        sta SCREEN_B + $3ff
        ldx #11
:       lda corners,x
        sta $d000,x
        dex
        bpl :-
        ldx #7
:       lda shades,x
        sta $d027,x
        dex
        bpl :-
        lda #$c0                ; the noise is twice as wide
        sta $d01d
        rts
corners: .byte WORD_X, WORD_Y, WORD_X + 24, WORD_Y, WORD_X + 48, WORD_Y
        .byte WORD_X + 1, WORD_Y + 1, WORD_X + 25, WORD_Y + 1, WORD_X + 49, WORD_Y + 1
shades: .byte 1, 1, 1, 0, 0, 0, 15, 1

.code
; an old tape: every 40 lines or so the picture is torn, and noise comes and goes
worn:   jsr dice
        and #3
        tax
        lda torn,x
        sta $d016
        jsr dice
        and #7
        tax
        lda calm,x
        sta $d00d
        lda calm + 3,x
        sta $d00f
        lda rnd
        ora #$18
        sta $d00c
        eor #$a5
        sta $d00e
        rts
dice:   lda rnd
        asl
        bcc :+
        eor #$1d
:       sta rnd
        rts
torn:   .byte 4, 5, 4, 2
calm:   .byte 84, 88, 117, 120, 149, 153, 190, 221, 87, 119, 191        ; lines where 21 more have no change

.segment "PICTURES"
pictures: .incbin "words.bin"   ; from tools/words.py
.assert pictures .mod 64 = 0, lderror, "sprites"
.code
