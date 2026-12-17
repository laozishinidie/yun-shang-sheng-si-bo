# 由 mc_bridge 自动生成：寻宝命中与目标失踪检测
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 1 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_pet,tag=yssb_pet_0,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 1 if loaded 0 64 0 unless entity @e[tag=yssb_pet,tag=yssb_pet_0] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 2 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_pet,tag=yssb_pet_1,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 2 if loaded 8 64 0 unless entity @e[tag=yssb_pet,tag=yssb_pet_1] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 3 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_pet,tag=yssb_pet_2,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 3 if loaded 16 64 0 unless entity @e[tag=yssb_pet,tag=yssb_pet_2] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 4 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_pet,tag=yssb_pet_3,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 4 if loaded 24 64 0 unless entity @e[tag=yssb_pet,tag=yssb_pet_3] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 5 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_pet,tag=yssb_pet_4,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 5 if loaded 32 64 0 unless entity @e[tag=yssb_pet,tag=yssb_pet_4] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 6 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_pet,tag=yssb_pet_5,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 6 if loaded 40 64 0 unless entity @e[tag=yssb_pet,tag=yssb_pet_5] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 7 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_visitor,tag=yssb_vis_0,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 7 if loaded -56 64 0 unless entity @e[tag=yssb_visitor,tag=yssb_vis_0] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 8 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_visitor,tag=yssb_vis_1,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 8 if loaded -50 64 0 unless entity @e[tag=yssb_visitor,tag=yssb_vis_1] run function yssb:hunt/target_lost
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 9 as @a[gamemode=!spectator] at @s if entity @e[tag=yssb_visitor,tag=yssb_vis_2,distance=..3] run function yssb:hunt/found
execute if score #hunt_active yssb_hunt matches 1 if score #hunt_target yssb_hunt matches 9 if loaded -44 64 0 unless entity @e[tag=yssb_visitor,tag=yssb_vis_2] run function yssb:hunt/target_lost
