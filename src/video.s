; As on a video recorder. Space or fire: stop, and go on. Cursor keys or the stick, held: left = back, right = forward.
; Every set begins with a whole picture. So back and forward go from set to set, about 4 of them a second: 4 times as fast as the film
SILENT = $6c00                  ; 256 x $88: the sound of a picture without sound
COARSE = 4                      ; so many pictures into a set, "back" goes to its beginning
SHAPE = (pictures - $4000) / 64 ; the VIC's number of the first sprite
WORD_X = 52
WORD_Y = 54
SPEED = 4                       ; pictures for the sound of one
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

.segment "VIDEO"
video_code:
not_playing:
        lda held
        and #12
        bne seek
        sta heading
        lda undone
        beq :+
        jsr begin_set
        lda #0
        sta undone
:       lda frozen
        bne still
        sta video               ; on with the film
        sta hush
        sta $d015
        jmp play

still:  ldx #PAUSE              ; ---- this picture once more
        jsr word
        jsr quiet
:       lda frame
        sec
        sbc target
        bmi :-
        jmp drawn

seek:   ldy #0                  ; ---- to the beginning of another set
        sty hush
        and #4
        beq :+
        iny
:       sty back
        jsr aim
        bcc @jump
        jsr squeal              ; the sound is not there yet: this picture stays
:       lda frame
        sec
        sbc target
        bmi :-
        jmp drawn
@jump:  stx set                 ; begin_set takes the first one after the last
        jsr squeal              ; first of all: its marks are what the sound finds its place on the screen with, and after a new picture's colours there is little time left
        ldx #FORWARD
        lda back
        beq :+
        ldx #BACK
:       jsr word
        jsr begin_set
        jmp @more
@time:  jsr squeal
@more:  lda chunk
        cmp #CHUNKS
        beq @ready
        jsr prepare
        lda frame
        sec
        sbc target
        bmi @more
        bpl @time
@ready: inc arm
        lda frame
        sec
        sbc target
        bmi :+
        lda arm                 ; just too late: it is shown two frames on, and they need sound too
        beq :+
        jsr squeal
:       ldx #2
:       lda first,x
        sta rec,x
        dex
        bpl :-
        jmp picture

; The sound runs on without a break as long as the key is held, and the picture follows it. -> x: the set to go to, or carry: none yet
aim:    ldx back
        inx
        cpx heading
        beq @on
        stx heading             ; ---- it has just been pressed: the sound begins where the film is
        ldx #2
:       lda rec,x
        sta aud,x
        dex
        bpl :-
        ldx cur
        jsr is_first
        beq :+
        inx
        lda back
        bne :+
        jsr around
:       stx aset
        ldx cur
        lda back
        beq @next
        lda since
        cmp #COARSE
        bcs @go
        dex
        bpl @go
@next:  inx                     ; or no further back than 0
@go:    clc
        rts
@on:    ldx aset
        lda back
        bne :+
        inx
        jsr around
        cpx cur                 ; equal: carry
        beq @wait
        clc
@wait:  rts
:       cpx cur
        rts
heading: .byte 0                ; 1 = forward, 2 = back, 0 = neither
aset:   .byte 0                 ; the set that the sound is in

; x: a set, or the one after the last -> 0
around: lda #0
        sta BANK
        lda SETS,x
        bpl :+
        ldx #0
:       rts

; does the picture of the sound begin a set?
is_first: lda aud + 2
        sta BANK
        ldy #3
        lda (aud),y
        rts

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

; ---- the sound of the next 4 pictures, or the last 4 backwards, in the time of one: every 4th sample of them
PART = SAMPLES / 4
squeal: ldx target
        inx
        inx
        stx target
        lda page
        sta pg
        eor #2
        sta page
        dex                     ; too late to write it? It must never lack its marks while it is played: rather the old sound once more
        cpx frame
        bmi too_late
        bne in_time
        lda ptr
        cmp #HEARD * 11 / 16
        bcc in_time
too_late:
        rts
in_time:
        lda #SPEED
        sta count
        lda #0
        sta base
@picture:
        lda back
        beq :+
        jsr is_first
        beq @before
        dec aset
        bpl @before
        inc aset                ; the film begins here: nothing before it
        lda #<SILENT
        ldx #>SILENT
        bne @from
@before: ldy #4
        jsr follow
:       lda aud + 2
        sta BANK
        ldx aud + 1
        lda aud
        clc
        adc #HEAD
        bcc @from
        inx
@from:  sta s
        stx s + 1
        lda pg
        sta @one + 2
        sta @two + 2
        lda base                ; a picture has two frames of sound, one in each half of the bytes
        clc
        ldx back
        bne @back
        sta @one + 1
        adc #PART
        sta @two + 1
        lda #(PART - 1) * 4    ; both are written from their ends
        ldy #<-4
        bne @go
@back:  sta @two + 1
        adc #PART
        sta @one + 1
        lda #0
        ldy #4
@go:    sta idx
        sty step
        ldx #PART - 1
@more:  ldy idx
        lda (s),y
        tay
        and #$0f
@one:   sta RING,x
        lda high,y
@two:   sta RING,x
        lda idx
        clc
        adc step
        sta idx
        dex
        bpl @more
        lda back
        bne :+
        ldy #0
        jsr follow
        jsr is_first
        beq :+
        ldx aset
        inx
        jsr around
        stx aset
:       lda base
        clc
        adc #2 * PART
        cmp #4 * PART
        bcc @same
        lda pg                  ; a frame is full: its marks at once, it may be played soon
        sta @mark + 2
        sta @marked + 2
        ldx #5 + NTSC
:       ldy special_at,x
@mark:  lda RING,y
        ora #$80
@marked: sta RING,y
        dex
        bpl :-
        inc pg
        lda #0
@same:  sta base
        dec count
        beq :+
        jmp @picture
:       rts

; y: 0 = to the next picture, 4 = to the one before
follow: lda aud + 2
        sta BANK
        lda (aud),y
        pha
        iny
        lda (aud),y
        tax
        iny
        lda (aud),y
        sta aud + 1
        stx aud
        pla
        sta aud + 2
        rts

; x: which word
word:   stx which
        lda #1
        sta video
        lda #$3f
        sta $d015
        ldx #7
:       lda corners,x
        sta $d000,x
        lda corners + 4,x
        sta $d004,x
        lda shades,x
        sta $d027,x
        dex
        bpl :-
        lda which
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
        rts
which:  .byte 0
corners: .byte WORD_X, WORD_Y, WORD_X + 24, WORD_Y, WORD_X + 48, WORD_Y
        .byte WORD_X + 1, WORD_Y + 1, WORD_X + 25, WORD_Y + 1, WORD_X + 49, WORD_Y + 1
shades: .byte 1, 1, 1, 0, 0, 0, 0, 0

.segment "PICTURES"
pictures: .incbin "words.bin"   ; from tools/words.py
.assert pictures .mod 64 = 0, lderror, "sprites"
.code
