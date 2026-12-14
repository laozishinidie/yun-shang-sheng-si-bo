# 云上生死簿 · 二期 MC 大世界版初始化
scoreboard objectives add yssb_tmp dummy
scoreboard objectives add yssb_timer dummy
scoreboard objectives add yssb_feed dummy
scoreboard objectives add yssb_pat dummy
scoreboard objectives add yssb_flower dummy
scoreboard objectives add yssb_egg dummy
scoreboard objectives add yssb_vfeed dummy
scoreboard objectives add yssb_vflower dummy
scoreboard objectives add yssb_tomb_flowers dummy
scoreboard objectives add yssb_pet_fed dummy
scoreboard objectives add yssb_visitor_fed dummy
scoreboard objectives add yssb_visitor_flowers dummy

# 常量计时器初始化
execute unless score #tick yssb_timer matches 0.. run scoreboard players set #tick yssb_timer 0
execute unless score #slow_tick yssb_timer matches 0.. run scoreboard players set #slow_tick yssb_timer 0
execute unless score #pant_cd yssb_timer matches 0.. run scoreboard players set #pant_cd yssb_timer 0
execute unless score #hungry_cd yssb_timer matches 0.. run scoreboard players set #hungry_cd yssb_timer 0
execute unless score #offline_cd yssb_timer matches 0.. run scoreboard players set #offline_cd yssb_timer 0

# 状态存储初始化
data modify storage yssb:state initialized set value 1b
data modify storage yssb:state version set value "2.0.0"

# 清理残留触发进度，确保右键可重复响应
advancement revoke @a only yssb:interact/pet
advancement revoke @a only yssb:interact/tomb
advancement revoke @a only yssb:interact/visitor

tellraw @a [{"text":"[云上生死簿] ","color":"gold"},{"text":"二期 MC 大世界引擎已加载（遥测默认关 · 无遗传 · 无买卖市场）。","color":"green"}]
