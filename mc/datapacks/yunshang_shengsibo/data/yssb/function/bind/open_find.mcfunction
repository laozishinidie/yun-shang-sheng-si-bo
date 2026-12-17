# 寻宠台：按账号当前绑定的槽位查表，指引宠物位置
scoreboard players set @s yssb_bind_mode 0
scoreboard players set @s yssb_bind_cd 0
scoreboard players set @s yssb_tmp 0
function yssb:generated/find_bound
execute if score @s yssb_tmp matches 1 run playsound minecraft:entity.experience_orb.pickup master @s ~ ~ ~ 0.8 1.4
execute if score @s yssb_tmp matches 0 run function yssb:bind/find_none
