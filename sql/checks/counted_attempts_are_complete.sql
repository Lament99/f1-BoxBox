select * from fct_undercuts
where excluded_because is null
  and (worked is null or gained_s is null or attacker is null or defender is null
       or gap_before_s < 0 or gap_before_s > 5);
