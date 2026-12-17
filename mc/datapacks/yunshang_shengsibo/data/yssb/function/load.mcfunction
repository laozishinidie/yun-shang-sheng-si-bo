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
scoreboard objectives add yssb_home_x dummy
scoreboard objectives add yssb_home_z dummy
scoreboard objectives add yssb_pos_x dummy
scoreboard objectives add yssb_pos_z dummy
scoreboard objectives add yssb_greet dummy
scoreboard objectives add yssb_bind dummy
scoreboard objectives add yssb_bind_try dummy
scoreboard objectives add yssb_bind_mode dummy
scoreboard objectives add yssb_bind_cd dummy
scoreboard objectives add yssb_lamps dummy
scoreboard objectives add yssb_hunt dummy
scoreboard objectives add yssb_hunt_wins dummy
scoreboard objectives add yssb_lang dummy
scoreboard objectives add yssb_lang_cmd trigger
scoreboard objectives add yssb_music dummy
scoreboard objectives add yssb_music_cmd trigger
scoreboard objectives add yssb_escape trigger
scoreboard objectives add yssb_spawned dummy
scoreboard objectives add yssb_hint_cd dummy
scoreboard objectives add yssb_music_cd dummy

# 常量计时器初始化
execute unless score #tick yssb_timer matches 0.. run scoreboard players set #tick yssb_timer 0
execute unless score #slow_tick yssb_timer matches 0.. run scoreboard players set #slow_tick yssb_timer 0
execute unless score #pant_cd yssb_timer matches 0.. run scoreboard players set #pant_cd yssb_timer 0
execute unless score #hungry_cd yssb_timer matches 0.. run scoreboard players set #hungry_cd yssb_timer 0
execute unless score #offline_cd yssb_timer matches 0.. run scoreboard players set #offline_cd yssb_timer 0
execute unless score #wander_cd yssb_timer matches 0.. run scoreboard players set #wander_cd yssb_timer 0
execute unless score #amb_cd yssb_timer matches 0.. run scoreboard players set #amb_cd yssb_timer 0
execute unless score #daytime yssb_timer matches 0.. run scoreboard players set #daytime yssb_timer 0
execute unless score #music_cd yssb_timer matches 0.. run scoreboard players set #music_cd yssb_timer 0
execute unless score #species_cd yssb_timer matches 0.. run scoreboard players set #species_cd yssb_timer 0

# 状态存储初始化
data modify storage yssb:state initialized set value 1b
data modify storage yssb:state version set value "2.2.0"

# 绑定模式只是临时状态；重载时清掉不会影响已经绑定的玩家账号分数
scoreboard players set @a yssb_bind_mode 0
scoreboard players set @a yssb_bind_cd 0

# 启用 trigger 指令（语言/音乐/回入口），重载后对在线玩家生效
scoreboard players enable @a yssb_lang_cmd
scoreboard players enable @a yssb_music_cmd
scoreboard players enable @a yssb_escape

# 寻宝小游戏进行中状态：重载时结束本轮，寻宝成功次数保留
scoreboard players set #hunt_active yssb_hunt 0
scoreboard players set #hunt_target yssb_hunt 0
scoreboard players set #hunt_total yssb_hunt 0

# 清理残留触发进度，确保右键可重复响应
advancement revoke @a only yssb:interact/pet
advancement revoke @a only yssb:interact/tomb
advancement revoke @a only yssb:interact/visitor
advancement revoke @a only yssb:interact/hunt
advancement revoke @a only yssb:interact/lang
advancement revoke @a only yssb:interact/music
advancement revoke @a only yssb:interact/escape

# 世界出生点 = 入口安全点，出生半径 0，保证新玩家落到西环路连接道上、面朝园区
execute in minecraft:overworld run setworldspawn -70 64 0 -90
gamerule spawnRadius 0

execute as @a unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[云上生死簿] ","color":"gold"},{"text":"二期 MC 大世界引擎已加载（遥测默认关 · 无遗传 · 无买卖市场）。入口「🌐 语言台」可切换中英文。","color":"green"}]
execute as @a if score @s yssb_lang matches 1 run tellraw @s [{"text":"[YSSB] ","color":"gold"},{"text":"Phase-2 park engine loaded (telemetry off). Use the 🌐 Language desk to switch to English.","color":"green"}]
