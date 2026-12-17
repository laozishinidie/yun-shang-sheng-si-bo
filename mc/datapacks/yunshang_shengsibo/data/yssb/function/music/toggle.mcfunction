# 切换当前玩家背景音乐开关（0/缺省=开启，1=静音），先快照旧值再翻转，按切换后状态提示
advancement revoke @s only yssb:interact/music
scoreboard players operation @s yssb_tmp = @s yssb_music
execute if score @s yssb_tmp matches 1 run scoreboard players set @s yssb_music 0
execute unless score @s yssb_tmp matches 1 run scoreboard players set @s yssb_music 1
execute unless score @s yssb_music matches 1 run tellraw @s [{"text":"[音乐 Music] ","color":"yellow"},{"text":"背景音乐已开启（白天/夜里会自动切换唱片）。","color":"green"}]
execute if score @s yssb_music matches 1 run tellraw @s [{"text":"[音乐 Music] ","color":"yellow"},{"text":"背景音乐已静音，再点一次恢复。","color":"gray"}]
execute unless score @s yssb_music matches 1 run tellraw @s [{"text":"[Music 音乐] ","color":"yellow"},{"text":"BGM enabled (day/night discs auto-switch).","color":"green"}]
execute if score @s yssb_music matches 1 run tellraw @s [{"text":"[Music 音乐] ","color":"yellow"},{"text":"BGM muted; click again to restore.","color":"gray"}]
