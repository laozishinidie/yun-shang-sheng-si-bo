# 飞行类（鹦鹉/悦灵/蜜蜂）：随机扑腾——上下小幅浮动 + 随机水平偏移
execute store result score @s yssb_tmp run random value 1..6
execute if score @s yssb_tmp matches 1 run data merge entity @s {Motion:[0.0d,0.14d,0.0d]}
execute if score @s yssb_tmp matches 2 run data merge entity @s {Motion:[0.0d,-0.06d,0.0d]}
execute if score @s yssb_tmp matches 3 run data merge entity @s {Motion:[0.09d,0.05d,0.0d]}
execute if score @s yssb_tmp matches 4 run data merge entity @s {Motion:[-0.09d,0.05d,0.0d]}
execute if score @s yssb_tmp matches 5 run data merge entity @s {Motion:[0.0d,0.05d,0.09d]}
execute if score @s yssb_tmp matches 6 run data merge entity @s {Motion:[0.0d,0.05d,-0.09d]}
