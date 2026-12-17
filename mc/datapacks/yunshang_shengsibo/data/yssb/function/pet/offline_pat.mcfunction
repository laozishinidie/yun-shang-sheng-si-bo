# 宕机宠物被点击时：温柔提示躺平中，不打扰睡觉
scoreboard players set @s yssb_tmp 1
playsound minecraft:block.amethyst_block.chime neutral @a[distance=..16] ~ ~1.0 ~ 0.5 0.75
particle minecraft:cloud ~ ~1.0 ~ 0.25 0.2 0.25 0.01 4 force
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[宠物园] ","color":"gray"},{"nbt":"CustomName","entity":"@e[tag=yssb_pet,tag=yssb_offline,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" 当前宕机躺平中，探针喊不醒它……先让它安静睡一会儿吧。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Pet Garden] ","color":"gray"},{"nbt":"CustomName","entity":"@e[tag=yssb_pet,tag=yssb_offline,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" is offline and flat; let it sleep quietly.","color":"#cbd5e1"}]
