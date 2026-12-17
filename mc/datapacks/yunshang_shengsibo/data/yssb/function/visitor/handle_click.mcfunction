# 访客宠物右键分发：绑定模式绑定账号 / 手持鲜花献花 / 手持食物投喂 / 空手摸头欢迎
scoreboard players set @s yssb_tmp 0
execute if score @s yssb_bind_mode matches 1 run function yssb:bind/capture_visitor
execute if score @s yssb_tmp matches 0 if items entity @s weapon.mainhand #yssb:tomb_flowers run function yssb:visitor/flower_visitor
execute if score @s yssb_tmp matches 0 if items entity @s weapon.mainhand #yssb:pet_food run function yssb:visitor/feed_visitor
execute if score @s yssb_tmp matches 0 run function yssb:visitor/pat_visitor
