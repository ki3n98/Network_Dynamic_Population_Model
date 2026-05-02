Objective:

This task reinforces your comprehension of the cascade effect and the Susceptible-Infectious-Recovered-Suseptible (SIRS) model. Your task involves creating a program to validate whether a set of selected initiators can trigger a complete cascade. Subsequently, you will develop a simulation to examine the propagation of COVID-19 using the SIRS model within a random directed graph. Additionally, it extends the model to simulate the impacts of shelter-in-place measures and vaccinations.
Requirements:

This is the command to execute the Python script called dynamic_population.py to simulate the spread of a phenomenon (e.g., a cascade or a pandemic) across a network. The simulation will take into account various parameters such as the initiator, the threshold for spreading, lifespan, sheltering, and vaccination. Follow the instructions below to complete the assignment.
The assignment requires that you create the Python program that runs in a terminal. The program accepts optional parameters. The command to execute the Python is shown in the following line:

python ./dynamic_population.py graph.gml --action [cascade|covid] --initiator m --threshold q --probability_of_infection p --probability_of_death q --lifespan l --shelter s --vaccination r --plot --interactive

Description of Parameters
The script dynamic_population.py must be located in the current directory. The program must read the file graph.gml that describes the main graph. The outputs of the program are plots including the resulting graph and the plots that can help to understand the behavior. Ensure robust file handling mechanisms such as error checking, file existence validation, and appropriate error messages.

--action [cascade|covid]

Either simulates a cascading effect through the network (e.g., information spread) or simulates the spread of a pandemic like COVID-19 across the network.

--initiator m

Choose the initial node(s) from which the action will start. Replace m with the specific node identifier(s) separated by commas.

--threshold q

Set the threshold value q (e.g., between 0 and 1) of the cascade effect.

--probability_of_infection p

Set the probability of infection p of the infections

--probability_of_death q

Set the probability q of death while infected 

--lifespan l

Define the lifespan l (e.g., a number of time steps or days) of the rounds.

--shelter s

Set the sheltering parameter s (e.g., a proportion or list of nodes that will be sheltered or protected from the infection).

--vaccination r

Set the vaccination rate or proportion r (e.g., a number between 0 and 1) representing the proportion of the network that is vaccinated.

--interactive 

Plot the graph and the state of the nodes for every round

--plot 

Plot the number of new infections per day when the simulation completes
Examples:

python ./dynamic_population.py graph.gml --action cascade --initiator 1,2,5 --threshold 0.33 --plot

This command executes the cascade with initiators 1,2 and 5 with a threshold 0.33 and plots the number of new infections per day.

python ./dynamic_population.py graph.gml --action covid --initiator 3,4 --probability_of_infection 0.02 --lifespan 100 --shelter 0.3 --vaccination 0.24

This command executes the pandemic simulation with initiators 3 and 4, probability of infecting of 0.02. It simulates 100-time steps (days) with 30 percent shelter in place and 24 percent of the population vaccinated. The output is a plot of the resulting graph.
Evaluation:

Your implementation will be evaluated based on correctness, efficiency, clarity of code, and the quality of graph visualization. Ensure that your program handles edge cases such as empty graphs, non-existent files, and invalid inputs gracefully.
Submission:

Submit your source code files along with a README.md file detailing instructions on how to use your program.