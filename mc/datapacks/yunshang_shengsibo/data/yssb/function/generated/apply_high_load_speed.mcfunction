# 由 mc_bridge 按 MC 版本自动生成：高负载服务器宠物减速喘气
execute as @e[tag=yssb_pet,tag=yssb_high_load,tag=!yssb_offline] run data merge entity @s {attributes:[{id:"minecraft:movement_speed",base:0.13d}]}
