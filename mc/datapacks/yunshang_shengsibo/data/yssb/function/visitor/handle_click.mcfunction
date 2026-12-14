# 访客宠物右键分发：手持鲜花献花 / 手持食物投喂 / 空手摸头欢迎
scoreboard players set @s yssb_tmp 0
execute if items entity @s weapon.mainhand #yssb:tomb_flowers run function yssb:visitor/flower_visitor
execute if score @s yssb_tmp matches 0 if items entity @s weapon.mainhand #yssb:pet_food run function yssb:visitor/feed_visitor
execute if score @s yssb_tmp matches 0 run function yssb:visitor/pat_visitor
