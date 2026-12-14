# 拉黑账号专属彩蛋：右键扔鸡蛋
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_egg 1
execute unless entity @s[gamemode=creative] unless entity @s[gamemode=spectator] run clear @s #yssb:bad_eggs 1

playsound minecraft:entity.egg.throw players @a[distance=..16] ~ ~1.2 ~ 0.85 0.9
particle minecraft:large_smoke ~ ~1.4 ~ 0.35 0.3 0.35 0.02 6 force
particle minecraft:angry_villager ~ ~1.7 ~ 0.3 0.25 0.3 0.0 3 force

tellraw @a[distance=..24] [{"text":"[云上墓园] ","color":"red"},{"selector":"@s","color":"yellow"},{"text":" 朝拉黑墓碑 ","color":"#fecdd3"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6]","interpret":true},{"text":" 扔了一颗鸡蛋——这块碑，不配花，只配鸡蛋。","color":"#fecdd3"}]
