# The decay law and the half-life

A one-page summary, written for the teachme demonstration unit.

## The decay law

A sample holds N nuclei. Each nucleus has the same constant chance of
decaying in each second, whatever its age. The number that decay per second
is then proportional to the number still there:

    dN/dt = -λ N

λ is the decay constant, in units of 1 / time. The solution is

    N(t) = N0 exp(-λ t)

where N0 is the number at t = 0.

## The half-life

The half-life is the time for N to fall to half of any starting value. Set
N(t) = N0 / 2:

    exp(-λ t) = 1/2
    -λ t = ln(1/2) = -ln 2
    t = ln 2 / λ

N0 has cancelled, so the half-life is the same wherever the count starts.
ln 2 is about 0.693.

## Many half-lives

Each half-life halves what is left. After n half-lives the fraction left is

    (1/2)^n = 2^(-n)

After 3 half-lives, 1/8 is left. The amount lost per half-life is not
constant; the fraction lost is.
