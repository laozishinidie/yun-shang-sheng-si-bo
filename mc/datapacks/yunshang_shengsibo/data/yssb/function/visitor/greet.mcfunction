# 访客迎宾：玩家走近访客驿站欢迎一次，离开后由 tick_slow 重置
scoreboard players set @s yssb_greet 1
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[云上生死簿] ","color":"gold"},{"text":"欢迎来园区串门：入口可看访客名片、绑定宠物、寻宠和合影。","color":"green"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[YSSB] ","color":"gold"},{"text":"Welcome! At the entrance you can view visitor cards, bind, find pets and take photos.","color":"green"}]
playsound minecraft:entity.villager.ambient neutral @s ~ ~ ~ 0.7 1.2
execute at @s run particle minecraft:happy_villager ~ ~1.5 ~ 0.5 0.5 0.5 0.03 10 normal
