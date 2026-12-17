# 拉黑账号专属彩蛋：右键扔鸡蛋
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_egg 1
execute unless entity @s[gamemode=creative] unless entity @s[gamemode=spectator] run clear @s #yssb:bad_eggs 1

playsound minecraft:entity.egg_throw player @a[distance=..16] ~ ~1.2 ~ 0.85 0.9
particle minecraft:large_smoke ~ ~1.4 ~ 0.35 0.3 0.35 0.02 6 force
particle minecraft:angry_villager ~ ~1.7 ~ 0.3 0.25 0.3 0.0 3 force

tag @s add yssb_actor
execute as @a[distance=..24] unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[云上墓园] ","color":"red"},{"selector":"@e[tag=yssb_actor,limit=1]","color":"yellow"},{"text":" 朝拉黑墓碑 ","color":"#fecdd3"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6]","interpret":true},{"text":" 扔了一颗鸡蛋——这块碑，不配花，只配鸡蛋。","color":"#fecdd3"}]
execute as @a[distance=..24] if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Graveyard] ","color":"red"},{"selector":"@e[tag=yssb_actor,limit=1]","color":"yellow"},{"text":" threw an egg at the shunned tomb ","color":"#fecdd3"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6]","interpret":true},{"text":".","color":"#fecdd3"}]
tag @s remove yssb_actor
