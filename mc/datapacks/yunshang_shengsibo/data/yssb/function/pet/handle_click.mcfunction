# 宠物右键分发：宕机安抚 / 手持食物喂食 / 空手摸头
scoreboard players set @s yssb_tmp 0
execute if entity @e[tag=yssb_pet,tag=yssb_offline,limit=1,sort=nearest,distance=..4] run function yssb:pet/offline_pat
execute if score @s yssb_tmp matches 0 if items entity @s weapon.mainhand #yssb:pet_food run function yssb:pet/feed
execute if score @s yssb_tmp matches 0 run function yssb:pet/pet_pat
