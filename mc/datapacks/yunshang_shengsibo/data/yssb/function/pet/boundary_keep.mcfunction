# 宠物园溜达守护：水生宠物防陆地窒息 + 保持持久存在不自然消失
scoreboard players set #slow_tick yssb_timer 0
execute as @e[tag=yssb_pet,tag=yssb_aquatic] run data merge entity @s {Air:300s,PersistenceRequired:1b}
execute as @e[tag=yssb_visitor,tag=yssb_aquatic] run data merge entity @s {Air:300s,PersistenceRequired:1b}
execute as @e[tag=yssb_pet,tag=!yssb_offline] run data merge entity @s {PersistenceRequired:1b,Invulnerable:1b}
execute as @e[tag=yssb_visitor,tag=!yssb_offline] run data merge entity @s {PersistenceRequired:1b,Invulnerable:1b}
