project_open fuzz
create_timing_netlist
create_clock -name K -period 20.833 [get_ports {K}]
update_timing_netlist
foreach_in_collection op [get_available_operating_conditions] {
  set_operating_conditions $op
  update_timing_netlist
  set c [get_operating_conditions_info $op -display_name]
  foreach mm {-min_path} {
    foreach_in_collection p [get_path -from [get_cells {*riWE}] -to [get_registers {*porta_we_reg*}] $mm -npaths 10] {
      set th ""
      foreach_in_collection a [get_path_info $p -arrival_points] { if {[catch {append th " [get_node_info -name [get_point_info $a -node]]/[get_point_info $a -type]/[get_point_info $a -incremental_delay]"}]} { append th " ?" } }
      puts "T\t$c\t$mm\t[get_path_info $p -arrival_time]\t[get_node_info -name [get_path_info $p -from]]\t[get_node_info -name [get_path_info $p -to]]\t$th"
    }
  }
}
