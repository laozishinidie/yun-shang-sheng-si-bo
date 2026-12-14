# 串门投喂访客宠物（仅本地动画与计分，不回传任何数据）
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_vfeed 1
execute as @e[tag=yssb_visitor_interact,limit=1,sort=nearest,distance=..6] run scoreboard players add @s yssb_visitor_fed 1
execute unless entity @s[gamemode=creative] unless entity @s[gamemode=spectator] run clear @s #yssb:pet_food 1

playsound minecraft:entity.generic.eat neutral @a[distance=..16] ~ ~1.2 ~ 0.85 1.1
particle minecraft:heart ~ ~1.7 ~ 0.45 0.4 0.45 0.02 7 force
particle minecraft:happy_villager ~ ~1.5 ~ 0.4 0.35 0.4 0.02 6 force
effect give @e[tag=yssb_visitor,limit=1,sort=nearest,distance=..4] minecraft:regeneration 3 0 true

tellraw @s [{"text":"[访客驿站] ","color":"aqua"},{"text":"你热情款待了来访宠物 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_visitor,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":"！（纯本地互动，不回传任何数据）","color":"#86efac"}]
