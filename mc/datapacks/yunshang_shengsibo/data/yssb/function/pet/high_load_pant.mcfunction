# 负载高：生物喘气变慢（白雾喘气粒子 + 喘气音效 + 保持低移动速度）
scoreboard players set #pant_cd yssb_timer 0
execute as @e[tag=yssb_pet,tag=yssb_high_load,tag=!yssb_offline] at @s run playsound minecraft:entity.panda.pant neutral @a[distance=..20] ~ ~1.2 ~ 0.6 0.8
execute as @e[tag=yssb_pet,tag=yssb_high_load,tag=!yssb_offline] at @s run particle minecraft:cloud ~ ~1.45 ~ 0.3 0.2 0.3 0.02 4 force
execute as @e[tag=yssb_pet,tag=yssb_high_load,tag=!yssb_offline] at @s run particle minecraft:poof ~ ~1.2 ~ 0.2 0.15 0.2 0.01 2 force
function yssb:generated/apply_high_load_speed
