# Filter terminal output after tee has saved the complete solver log.
/^Time = [0-9]+s$/ {
    step = $3 + 0
    next
}
/Solving for .*Initial residual =/ { next }
/^time step continuity errors/ { next }
/^ExecutionTime =/ {
    if (++count == 1 || count % 100 == 0) {
        print "Iteration", step, "| elapsed", $7, "s"
        fflush()
    }
    next
}
NF { print; fflush() }
