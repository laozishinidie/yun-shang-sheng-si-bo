# 活园区：在线宠物窝棚半径内小幅走动、转头看人；高负载停下趴着；夜晚回窝
execute if entity @s[tag=yssb_high_load] run data merge entity @s {NoAI:1b,Motion:[0.0d,0.0d,0.0d]}
execute if entity @s[tag=yssb_high_load] run return 0
execute if score #daytime yssb_timer matches 12000..23999 run data merge entity @s {NoAI:1b}
execute if score #daytime yssb_timer matches 12000..23999 run function yssb:pet/return_home
execute if score #daytime yssb_timer matches 12000..23999 run return 0
data merge entity @s {NoAI:0b}
execute at @s if entity @a[distance=..8] run tp @s ~ ~ ~ facing entity @a[distance=..8,sort=nearest,limit=1] eyes
execute if entity @s[tag=yssb_aquatic] run return 0
execute if entity @s[tag=yssb_mv_fly] run function yssb:pet/wander_fly
execute if entity @s[tag=yssb_mv_fly] run return 0
execute if entity @s[tag=yssb_mv_hop] run function yssb:pet/wander_hop
execute if entity @s[tag=yssb_mv_hop] run return 0
execute if entity @s[tag=yssb_mv_waddle] run function yssb:pet/wander_waddle
execute if entity @s[tag=yssb_mv_waddle] run return 0
execute unless score @s yssb_home_x matches -1000000..1000000 run return 0
execute store result score @s yssb_pos_x run data get entity @s Pos[0] 1
execute store result score @s yssb_pos_z run data get entity @s Pos[2] 1
scoreboard players operation @s yssb_pos_x -= @s yssb_home_x
scoreboard players operation @s yssb_pos_z -= @s yssb_home_z
execute if score @s yssb_pos_x matches 3.. at @s run tp @s ~-0.8 ~ ~
execute if score @s yssb_pos_x matches 3.. run return 0
execute if score @s yssb_pos_x matches ..-3 at @s run tp @s ~0.8 ~ ~
execute if score @s yssb_pos_x matches ..-3 run return 0
execute if score @s yssb_pos_z matches 3.. at @s run tp @s ~ ~ ~-0.8
execute if score @s yssb_pos_z matches 3.. run return 0
execute if score @s yssb_pos_z matches ..-3 at @s run tp @s ~ ~ ~0.8
execute if score @s yssb_pos_z matches ..-3 run return 0
execute store result score @s yssb_tmp run random value 1..8
execute if score @s yssb_tmp matches 1 run data merge entity @s {Motion:[0.0d,0.0d,0.07d]}
execute if score @s yssb_tmp matches 1 at @s run tp @s ~ ~ ~ 0 0
execute if score @s yssb_tmp matches 2 run data merge entity @s {Motion:[-0.07d,0.0d,0.0d]}
execute if score @s yssb_tmp matches 2 at @s run tp @s ~ ~ ~ 90 0
execute if score @s yssb_tmp matches 3 run data merge entity @s {Motion:[0.0d,0.0d,-0.07d]}
execute if score @s yssb_tmp matches 3 at @s run tp @s ~ ~ ~ 180 0
execute if score @s yssb_tmp matches 4 run data merge entity @s {Motion:[0.07d,0.0d,0.0d]}
execute if score @s yssb_tmp matches 4 at @s run tp @s ~ ~ ~ -90 0
execute if score @s yssb_tmp matches 5..6 run data merge entity @s {Motion:[0.0d,0.0d,0.0d]}
execute if score @s yssb_tmp matches 7 at @s if entity @a[distance=..12] run tp @s ~ ~ ~ facing entity @a[distance=..12,sort=nearest,limit=1] eyes
