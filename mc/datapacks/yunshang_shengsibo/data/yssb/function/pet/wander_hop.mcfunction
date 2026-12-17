# 蹦跳类（兔子/青蛙）：小幅跳跃 + 随机朝向
execute store result score @s yssb_tmp run random value 1..4
execute if score @s yssb_tmp matches 1 run data merge entity @s {Motion:[0.12d,0.28d,0.0d]}
execute if score @s yssb_tmp matches 2 run data merge entity @s {Motion:[-0.12d,0.28d,0.0d]}
execute if score @s yssb_tmp matches 3 run data merge entity @s {Motion:[0.0d,0.28d,0.12d]}
execute if score @s yssb_tmp matches 4 run data merge entity @s {Motion:[0.0d,0.28d,-0.12d]}
execute if score @s yssb_tmp matches 1 at @s run tp @s ~ ~ ~ 0 0
execute if score @s yssb_tmp matches 2 at @s run tp @s ~ ~ ~ 180 0
execute if score @s yssb_tmp matches 3 at @s run tp @s ~ ~ ~ 90 0
execute if score @s yssb_tmp matches 4 at @s run tp @s ~ ~ ~ -90 0
