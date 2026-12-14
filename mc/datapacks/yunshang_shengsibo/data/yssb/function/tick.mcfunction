# 云上生死簿 · 每 tick 主循环
scoreboard players add #tick yssb_timer 1

# 每次同步后自动生成的实体绑定与头顶跟随（默认空函数，由 mc_bridge 生成）
function yssb:generated/sync_bindings

# 安全兜底：清理可能残留的右键触发进度
execute as @a[advancements={yssb:interact/pet=true}] run function yssb:pet/interact
execute as @a[advancements={yssb:interact/tomb=true}] run function yssb:tomb/interact
execute as @a[advancements={yssb:interact/visitor=true}] run function yssb:visitor/interact

# 每 10 tick（0.5 秒）执行一次中频状态维护
execute if score #tick yssb_timer matches 10.. run function yssb:tick_slow
