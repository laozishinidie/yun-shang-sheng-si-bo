# 近距离交互提示（每 2 秒由 tick_slow 调度，按玩家语言显示 actionbar）
execute at @s if entity @e[tag=yssb_desk,distance=..3.5,limit=1] run function yssb:hint/desk
execute at @s if entity @e[tag=yssb_tomb_interact,distance=..3.5,limit=1] run function yssb:hint/tomb
execute at @s if entity @e[tag=yssb_pet_interact,distance=..3.5,limit=1] run function yssb:hint/pet
execute at @s if entity @e[tag=yssb_visitor_interact,distance=..3.5,limit=1] run function yssb:hint/visitor
