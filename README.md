Distributed Data Center
This project builds a small distributed data center for managing users, articles and reading activity.

We will use two MySQL databases to store the relational data and apply the data placement rules from the project brief. Hadoop HDFS will store article text, images and videos. A FastAPI backend will coordinate requests between the databases and HDFS. The user interface will be built with React and TypeScript.

The project will support data loading, distributed queries, the generation of Be-Read and Popular-Rank data, and basic monitoring of the databases and stored data.

We will focus first on the required features and use the 10 GB generated dataset. Advanced features such as standby servers and data migration are outside the initial scope.