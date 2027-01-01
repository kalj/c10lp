project_open fuzz
create_timing_netlist
create_clock -name K -period 20.833 [get_ports {K}]
update_timing_netlist
foreach_in_collection op [get_available_operating_conditions] {
  set_operating_conditions $op
  update_timing_netlist
  set c [get_operating_conditions_info $op -display_name]
  set h [lindex [report_timing -hold -npaths 1 -panel_name h] 1]
  puts "CORNER $c worst hold $h"
  foreach_in_collection p [get_timing_paths -hold -npaths 100000 -nworst 1 -pairs_only -to [get_registers {*ram_block*}]] {
    puts "P\t$c\t[get_path_info $p -slack]\t[get_node_info -name [get_path_info $p -from]]\t[get_node_info -name [get_path_info $p -to]]"
  }
}
