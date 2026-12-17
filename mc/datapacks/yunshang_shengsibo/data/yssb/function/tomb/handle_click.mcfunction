# 墓碑右键分发：手持蜡烛/火把点灯 / 手持鲜花献花 / 拉黑账号扔鸡蛋 / 空手鞠躬祈福献花
scoreboard players set @s yssb_tmp 0
execute if items entity @s weapon.mainhand #yssb:memorial_lamps run function yssb:tomb/light_candle
execute if score @s yssb_tmp matches 0 if items entity @s weapon.mainhand #yssb:tomb_flowers run function yssb:tomb/offer_flower
execute if score @s yssb_tmp matches 0 if entity @e[tag=yssb_tomb_interact,tag=yssb_loathed,limit=1,sort=nearest,distance=..6] if items entity @s weapon.mainhand #yssb:bad_eggs run function yssb:tomb/throw_egg
execute if score @s yssb_tmp matches 0 run function yssb:tomb/offer_bless
