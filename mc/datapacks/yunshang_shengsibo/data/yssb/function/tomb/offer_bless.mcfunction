# 玩家空手右键墓碑祈福献花：温柔粒子 + 讣告悼念提示 + 计分
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_flower 1
execute as @e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6] run scoreboard players add @s yssb_tomb_flowers 1

playsound minecraft:block.amethyst_block.chime player @a[distance=..16] ~ ~1.2 ~ 0.7 1.0
particle minecraft:end_rod ~ ~1.6 ~ 0.4 0.4 0.4 0.015 6 force
particle minecraft:heart ~ ~1.4 ~ 0.35 0.3 0.35 0.015 3 force

execute store result score @s yssb_tmp run scoreboard players get @e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6] yssb_tomb_flowers
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[云上墓园 · 悼念] ","color":"gold"},{"selector":"@s","color":"aqua"},{"text":" 在 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6]","interpret":true},{"text":" 墓前献上哀思（当前墓碑累计献花 ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_tmp"},"color":"gold"},{"text":" 次）。","color":"#e2e8f0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Memorial] ","color":"gold"},{"selector":"@s","color":"aqua"},{"text":" paid respects at ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6]","interpret":true},{"text":" (flowers ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_tmp"},"color":"gold"},{"text":").","color":"#e2e8f0"}]
