# 给访客宠物献花（花瓣与爱心粒子，不回传任何数据）
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_vflower 1
execute as @e[tag=yssb_visitor_interact,limit=1,sort=nearest,distance=..6] run scoreboard players add @s yssb_visitor_flowers 1
execute unless entity @s[gamemode=creative] unless entity @s[gamemode=spectator] run clear @s #yssb:tomb_flowers 1

playsound minecraft:block.amethyst_block.chime player @a[distance=..16] ~ ~1.2 ~ 0.85 1.2
particle minecraft:cherry_leaves ~ ~1.7 ~ 0.5 0.4 0.5 0.03 10 force
particle minecraft:heart ~ ~1.5 ~ 0.4 0.35 0.4 0.02 4 force

execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客驿站] ","color":"aqua"},{"text":"你送给访客宠物 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_visitor,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" 一朵鲜花，它开心地转了个圈！","color":"#bbf7d0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Visitor Station] ","color":"aqua"},{"text":"You gave visitor pet ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_visitor,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" a flower; it spun happily!","color":"#bbf7d0"}]
