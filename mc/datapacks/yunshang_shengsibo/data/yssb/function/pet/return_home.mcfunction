# 夜晚回窝：离窝远就往窝走，到了停下冒 Zzz
execute unless score @s yssb_home_x matches -1000000..1000000 run return 0
execute store result score @s yssb_pos_x run data get entity @s Pos[0] 1
execute store result score @s yssb_pos_z run data get entity @s Pos[2] 1
scoreboard players operation @s yssb_pos_x -= @s yssb_home_x
scoreboard players operation @s yssb_pos_z -= @s yssb_home_z
execute if score @s yssb_pos_x matches 2.. at @s run tp @s ~-0.8 ~ ~
execute if score @s yssb_pos_x matches 2.. run return 0
execute if score @s yssb_pos_x matches ..-2 at @s run tp @s ~0.8 ~ ~
execute if score @s yssb_pos_x matches ..-2 run return 0
execute if score @s yssb_pos_z matches 2.. at @s run tp @s ~ ~ ~-0.8
execute if score @s yssb_pos_z matches 2.. run return 0
execute if score @s yssb_pos_z matches ..-2 at @s run tp @s ~ ~ ~0.8
execute if score @s yssb_pos_z matches ..-2 run return 0
data merge entity @s {Motion:[0.0d,0.0d,0.0d]}
execute store result score @s yssb_tmp run random value 1..3
execute if score @s yssb_tmp matches 1 at @s run particle minecraft:cloud ~ ~1.3 ~ 0.15 0.1 0.15 0.01 1 normal
