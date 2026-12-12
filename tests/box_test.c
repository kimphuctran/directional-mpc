/* H = I, W = I. The exact minimiser is clip(-f, -1, 1).
   On the scalar grid {-1, 0, 1}, the interior boundaries are +/- 1/2. */
#include <stdio.h>
#include "../src/box_audit.c"

static int check_case(const char *name, double linear, double witness,
                      int32_t code, int expected)
{
    const double identity[] = {1, 0, 0, 1};
    const double f[] = {linear, 0};
    const double v[] = {witness, 0};
    int status = verify_boxes(2, 1, 1, 1, identity, identity, identity,
                              f, v, &code);
    if (status == expected)
        return 0;
    fprintf(stderr, "%s returned %d (expected %d)\n", name, status, expected);
    return 1;
}

int main(void)
{
    int failures = 0;
    failures += check_case("positive command", -0.75, 0.625, 1, 0);
    failures += check_case("negative command",  0.75, -0.625, -1, 0);
    failures += check_case("saturation", -2, 1, 1, 0);
    failures += check_case("wrong code", -0.75, 0.625, 0, 1);
    failures += check_case("tie", -0.5, 0.5, 1, 1);
    failures += check_case("infeasible witness", 0, 1.25, 1, -3);
    failures += check_case("invalid code", 0, 0, 2, -2);
    if (failures)
        return 1;
    puts("Box audit passed all seven cases.");
    return 0;
}
