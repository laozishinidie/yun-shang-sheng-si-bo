# 新玩家进服：送到入口安全点、设出生点、启用 trigger、发用法提示、播一次当前时段音乐
function yssb:generated/spawn_entry
scoreboard players set @s yssb_spawned 1
scoreboard players enable @s yssb_lang_cmd
scoreboard players enable @s yssb_music_cmd
scoreboard players enable @s yssb_escape
function yssb:lang/notify
execute unless score @s yssb_music matches 1 if score #daytime yssb_timer matches 0..11999 run playsound minecraft:music_disc.cat music @s ~ ~ ~ 0.5 1
execute unless score @s yssb_music matches 1 if score #daytime yssb_timer matches 12000..23999 run playsound minecraft:music_disc.mellohi music @s ~ ~ ~ 0.5 1
