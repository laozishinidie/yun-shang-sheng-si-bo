execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客合影] ","color":"light_purple"},{"text":"访客已回到槽位并面向镜头，3 秒后闪光；请站在入口蓝色地垫上准备截图。","color":"#e2e8f0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Photo] ","color":"light_purple"},{"text":"Visitor posed; flash in 3s. Stand on the blue mat to screenshot.","color":"#e2e8f0"}]
execute at @e[tag=yssb_photo_desk,limit=1] as @a[distance=..30] unless score @s yssb_lang matches 1 run title @s actionbar [{"text":"合影准备：3 秒后闪光","color":"gold"}]
execute at @e[tag=yssb_photo_desk,limit=1] as @a[distance=..30] if score @s yssb_lang matches 1 run title @s actionbar [{"text":"Photo ready: flash in 3s","color":"gold"}]
execute at @e[tag=yssb_photo_desk,limit=1] run playsound minecraft:block.note_block.pling master @a[distance=..24] ~ ~ ~ 0.8 1.2
schedule function yssb:photo/flash 3s
