# 3 秒后镜头闪光（schedule 无玩家上下文，按合影点实体位置播放）
execute at @e[tag=yssb_photo_desk,limit=1] run playsound minecraft:entity.firework_rocket.twinkle master @a[distance=..30] ~ ~1.2 ~ 1.0 0.9
execute at @e[tag=yssb_photo_desk,limit=1] run particle minecraft:end_rod ~ ~1.6 ~ 0.5 0.8 0.5 0.05 18 force
execute at @e[tag=yssb_photo_desk,limit=1] run particle minecraft:firework ~ ~1.6 ~ 0.4 0.6 0.4 0.05 12 force
execute as @e[tag=yssb_visitor] at @s run particle minecraft:happy_villager ~ ~1.2 ~ 0.3 0.4 0.3 0.02 4 force
