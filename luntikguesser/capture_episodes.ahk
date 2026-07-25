#SingleInstance Force

global ep := 1
global running := false

F1::
    running := true
    ep := 1
    Gosub, Next
return

F2::
    running := !running
    if running
        Gosub, Next
return

F3::
    running := false
return

Next:
    if (!running || ep > 572)
        return
    
    Send, ^t
    Sleep, 2000
    
    url := "https://www.youtube.com/results?search_query=%D0%BB%D1%83%D0%BD%D1%82%D0%B8%D0%BA+" . ep . "+%D1%81%D0%B5%D1%80%D0%B8%D1%8F"
    Clipboard := url
    Sleep, 500
    Send, ^v
    Sleep, 500
    Send, {Enter}
    Sleep, 6000
    
    MouseClick, left, 679, 339
    Sleep, 7000
    
    MouseClick, left, 960, 540
    Sleep, 500
    
    MouseClick, left, 690, 837
    Sleep, 300
    MouseClick, left, 700, 837
    Sleep, 300
    MouseClick, left, 680, 837
    Sleep, 3000
    
    MouseClick, left, 1300, 880
    Sleep, 6000
    
    Send, #{PrintScreen}
    Sleep, 3000
    
    Send, {Escape}
    Sleep, 1000
    
    Send, ^w
    Sleep, 2000
    
    ep++
    Gosub, Next
return
