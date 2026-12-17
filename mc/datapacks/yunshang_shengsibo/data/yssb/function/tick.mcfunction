# 云上生死簿 · 每 tick 主循环
scoreboard players add #tick yssb_timer 1

# 每次同步后自动生成的实体绑定与头顶跟随（默认空函数，由 mc_bridge 生成）
function yssb:generated/sync_bindings

# 安全兜底：清理可能残留的右键触发进度
execute as @a[advancements={yssb:interact/pet=true}] run function yssb:pet/interact
execute as @a[advancements={yssb:interact/tomb=true}] run function yssb:tomb/interact
execute as @a[advancements={yssb:interact/visitor=true}] run function yssb:visitor/interact
execute as @a[advancements={yssb:interact/desk=true}] run function yssb:bind/interact
execute as @a[advancements={yssb:interact/cards=true}] run function yssb:visitor/show_cards
execute as @a[advancements={yssb:interact/photo=true}] run function yssb:photo/take
execute as @a[advancements={yssb:interact/report=true}] run function yssb:report/read
execute as @a[advancements={yssb:interact/hunt=true}] run function yssb:hunt/start
execute as @a[advancements={yssb:interact/lang=true}] run function yssb:lang/toggle
execute as @a[advancements={yssb:interact/music=true}] run function yssb:music/toggle
execute as @a[advancements={yssb:interact/escape=true}] run function yssb:spawn/escape

# 语言 / 音乐 / 回入口 触发指令处理（/trigger）
execute as @a run scoreboard players enable @s yssb_lang_cmd
execute as @a run scoreboard players enable @s yssb_music_cmd
execute as @a run scoreboard players enable @s yssb_escape
execute as @a[scores={yssb_lang_cmd=1..}] run function yssb:lang/toggle
execute as @a[scores={yssb_lang_cmd=1..}] run scoreboard players set @s yssb_lang_cmd 0
execute as @a[scores={yssb_music_cmd=1..}] run function yssb:music/toggle
execute as @a[scores={yssb_music_cmd=1..}] run scoreboard players set @s yssb_music_cmd 0
execute as @a[scores={yssb_escape=1..}] run function yssb:spawn/escape
execute as @a[scores={yssb_escape=1..}] run scoreboard players set @s yssb_escape 0

# 新玩家进服：送到入口安全点 + 用法提示 + 当前时段音乐
execute as @a unless score @s yssb_spawned matches 1 run function yssb:spawn/join

# 每 10 tick（0.5 秒）执行一次中频状态维护
execute if score #tick yssb_timer matches 10.. run function yssb:tick_slow
