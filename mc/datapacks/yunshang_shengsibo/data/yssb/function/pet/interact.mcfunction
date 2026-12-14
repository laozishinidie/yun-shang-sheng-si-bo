# 玩家右键服务器宠物交互命中框
advancement revoke @s only yssb:interact/pet
execute as @s at @s at @e[tag=yssb_pet_interact,limit=1,sort=nearest,distance=..6] run function yssb:pet/handle_click
