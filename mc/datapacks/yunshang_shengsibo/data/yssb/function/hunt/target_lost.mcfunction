# 目标宠物在同步后离开园区：结束本轮，避免寻宝卡死
scoreboard players set #hunt_active yssb_hunt 0
execute as @a unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宝台] ","color":"gold"},{"text":"本轮藏宝宠物已离开园区，寻宝结束；可在寻宝台重新开始。","color":"#cbd5e1"}]
execute as @a if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Treasure Hunt] ","color":"gold"},{"text":"The treasure pet left the park; hunt ended. Start again at the Hunt desk.","color":"#cbd5e1"}]
