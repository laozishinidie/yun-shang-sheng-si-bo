# 玩家手持鲜花右键墓碑献花：粒子效果 + 柔和音效 + 墓前种花 + 计分广播
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_flower 1
execute as @e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6] run scoreboard players add @s yssb_tomb_flowers 1

# 生存/冒险模式下消耗 1 朵花
execute unless entity @s[gamemode=creative] unless entity @s[gamemode=spectator] run clear @s #yssb:tomb_flowers 1

# 丰富三段粒子效果（樱花瓣 + 爱心 + 绿星）+ 紫水晶风铃音效
playsound minecraft:block.amethyst_block.chime player @a[distance=..16] ~ ~1.2 ~ 0.9 1.15
particle minecraft:cherry_leaves ~ ~1.7 ~ 0.55 0.45 0.55 0.03 12 force
particle minecraft:heart ~ ~1.5 ~ 0.4 0.35 0.4 0.02 4 force
particle minecraft:happy_villager ~ ~1.3 ~ 0.4 0.35 0.4 0.02 8 force

# 墓前前方 1 格若为空且脚下是草/土类方块，自动种下一朵纪念虞美人
execute if block ~ ~ ~1 minecraft:air if block ~ ~-1 ~1 #minecraft:dirt run setblock ~ ~ ~1 minecraft:poppy

tag @s add yssb_actor
execute as @a[distance=..24] unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[云上墓园] ","color":"gold"},{"selector":"@e[tag=yssb_actor,limit=1]","color":"aqua"},{"text":" 向 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6]","interpret":true},{"text":" 献上了一朵鲜花。","color":"#bbf7d0"}]
execute as @a[distance=..24] if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Graveyard] ","color":"gold"},{"selector":"@e[tag=yssb_actor,limit=1]","color":"aqua"},{"text":" offered a flower to ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6]","interpret":true},{"text":".","color":"#bbf7d0"}]
tag @s remove yssb_actor
