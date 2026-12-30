# Plan of the study (written on 30 December 2026, before any run of the study)

Working title: **Short tests, long performances: does clip-level motion tracking predict whether a robot finishes the show?**

## Why
Learned motion tracking is usually judged on short episodes that start anywhere in a movement. A robot on stage, or at work, has to go on for minutes without a second try. In Atlas NY27 (a simulated robot on two wheels that dances) the short test and the whole performance disagreed.

What was already known when this plan was written (it is what suggested the question, so it is not evidence for the answer): one policy, SuperMimic, seed 1, long continued training. 99.6% of 256 test episodes of 20 s were completed. If every stretch of 20 s were alike and independent, 95% of the robots would finish the 252 s show. 50 of 64 did (78%, 95% interval 67 to 86%). Nine of the 14 falls happened within 0.6 s of each other, in one step.

## Questions
- **Q1.** Does the usual short test, extrapolated, overestimate how many robots finish the whole performance? For which methods?
- **Q2.** Are the falls spread along the performance, or gathered in a few places? Are the places the same for different seeds, and for different methods?
- **Q3.** Does practice aimed at the places where a policy falls raise whole-performance success more than the same amount of ordinary practice?

## Hypotheses
- **H1.** The extrapolation from 20 s episodes is higher than the measured completion of the whole performance (mean over seeds, for each method).
- **H2.** At least half of the falls lie in at most 5% of the performance's time.
- **H3.** Aimed practice gives higher whole-performance completion than ordinary practice of the same length.

## What is trained
The same robot, motors, movements, senses, reward, network and time on the same GPU for both methods; every policy starts from nothing.
- **SuperMimic** (Liao et al., re-implemented): 5 seeds (1 to 5).
- **PPO** motion tracking (model-free), with the same reward: 5 seeds (1 to 5). Its number of robots and learning rate are chosen in a pilot with seed 0, by the short test only.
- The length of a training is fixed after a pilot with seed 0: the time at which SuperMimic's short test has stopped improving, at most 6 hours. Pilot runs are not used in the results.
- **Aimed practice (Q3):** from each of the 5 SuperMimic policies, 30 more minutes in two ways: ordinary, or with half of the starts drawn from the 4 s before the places where that policy fell in a separate search run.

The policy that is tested is always the last one of the training. No choice of the best seed or checkpoint.

## What is measured
- **Short test:** 1,024 episodes of 20 s starting anywhere in the show.
- **Whole performance:** 1,024 robots from the first second to the last (252 s), with new random numbers: motor strength, delay and starting errors as in training, no pushes.
- **Extrapolation:** short-test success to the power 252/20. A second, finer one uses the short test's falls by place in the show.
- **Under stress:** the whole performance with pushes, with motors 10 and 20% weaker, and with 5 and 10 kg more.
- Falls: the time in the show of each one. Tracking errors of joints, hands and place.

## How it is judged
The unit is the training (n = 5 for each method), not the robot. H1: the difference, extrapolation minus measured, with its 95% interval over seeds (t), for each method. H2: for each policy with at least 20 falls. H3: paired difference over the 5 seeds, with an exact sign-flip test. Everything else is described and called exploratory. All runs are reported, also failed ones, with the reason.

## Limits known from the start
Simulation only, one robot, one performance; estimated masses and motors; SuperMimic is a re-implementation on a task that is not its authors'; five seeds are few.
