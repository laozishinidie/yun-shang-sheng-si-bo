# 没有有效绑定或绑定目标已不在园区时的两种提示
execute if score @s yssb_bind matches 1.. unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"绑定的宠物已离开园区，请重新到「访客账号绑定台」绑定。","color":"#cbd5e1"}]
execute if score @s yssb_bind matches 1.. if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Your bound pet left the park; rebind at the Bind desk.","color":"#cbd5e1"}]
execute unless score @s yssb_bind matches 1.. unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"你还没有绑定宠物：先右键「访客账号绑定台」，再右键一只宠物。","color":"#cbd5e1"}]
execute unless score @s yssb_bind matches 1.. if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"No pet bound yet: right-click the Bind desk, then right-click a pet.","color":"#cbd5e1"}]
