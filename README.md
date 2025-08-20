# DEPLOYMENT DOCUMENTATION RICK & MORTY PROD CLUSTER


## Detailed setup, deployment, and testing instructions.


### Cluster

First of all, we have all the documents here, as per it will be easier to review, but in a real environment the app and Dockerfile creation would be in another repo, and the chart would be in another repo.

The main idea of this infrastructure is to have the capability to make a quick bootstrap of a cluster having as few as possible dependencies in between tools; just for that, Flux is used as a CDCD tool. The main idea is to first run minikube-launch.yml, with this a local minikube cluster with 3 nodes would be created (22 workers). Inn a real environment minikube won't be used, as itis not recommended in a production environment and there are some problematic known issues, but for this task and to show knowledge, I think that is enough (EKSS would be better in a real prod env). Also, just because of of the time limitation, the runner that is used is a local runner; in a real environment, we will have some nodes just for the runners to run those jobs.

Once we run  task, we will have a functional cluster with some kustomizations, the idea is to follow an order on bootstrap; for that, the kustomization have dependencies between each other. First of all, with the runner, we will create the flux-system kustomization; there, we will create all the other kustomizations. Then we have the sources; here,e, we create the HelmRepositories that will be used in the future to get the helmcharts. Then we have the vault kustomization. Vault will probably be the most important tool in the cluster; we will use it as secret storage and as a CA. The problem withth that tool is that some configuration of the auth and certificate management needs to be done by hand at the moment. In the future,re, the idea is to add a bootstrap job that realizes all those tasks without any manual step. Also, it would be nice to create PV backups so in a future bootstrap, we just need to add the backup as a PV. In a real environment, we will have some keys stored in AWS or GCP that will be used for AUTO-UNSEALING. After this kustomization we have external-secrets, in this one we will set up the tool to be prepared forr real vault paths and generate secrets that will be consumed by other tools such as the Rick&Morty API. The next one is cert-manager. This tool is just used to generate the ingress TLS certificate, but it gives us the capability to quickly create certificates, so for future scaling of the cluster, it, it is quite important to have ourour own CA. Ideally, I would like to run 2 Vault instances,one in a tooling cluster and one in this cluster, so in the tooling cluster, it would just serve as a CA that will be accessedd through an ingress, and in the local cluster, it will just serve as a secret store. The lastlast kustomization is the applications one. Here we have all the stuff that does not needn order to be deployed. Once we have the other tools, we have the cluster issuer declaration andand the metrics server thatwill be used by the HPA of the Rick & Morty API,I, and lastly we have the own API. We deploy it with the helm chart, and we just add the ingress and network policy stuff. I tried to make this tool as secureas possible; for that we have a nice securityContext and a very restrictive role and network policy.

The easiest way to test that it works if make a port-forward locally:

```sh
 k port-forward svc/ram-rick-sanchez-chart 8000:8000
```
Then to save in the database and cache all the character you will need to run a curl making a post to the fetch-and-store endpong
```sh
curl -X POST htp://127.0.0.1:8000/fetch-and-store

{"from_cache":true,"count":117}% 
```

Then to see the characters you can go to the browser and do like this:
![alt text](./images/image.png)

Then you can see the logs of the pod to check if the calls are shown in the logs

### API

- **cache.py**: 
  - get_redis() → creates and returns a single Redis connection if not already initialized
  - get_cached(key) → retrieves the value of a key from Redis
  - et_cached(key, value, ttl) → stores a value in Redis with a time-to-live

- **config.py**: instantiates the settings so you can use them anywhere in the app. In the container they will be accessed as an env variable (just for that using that library)

- **db.py**:
    - engine: creates an async SQLAlchemy engine using the database URL.

    - AsyncSessionLocal: factory for async DB sessions with AsyncSession.

    - get_db(): dependency that provides a DB session for each request.

    - init_db(): initializes the database by creating all tables from models.
- **main.py**:
    - IT creates a FastAPI app with DB (Postgres via SQLAlchemy), Redis cache, rate limiter, and RickClient.

    - On startup, initializes the DB and Redis; on shutdown, closes the RM API client.
    - POST /fetch-and-store → Fetches characters from the Rick & Morty API, stores them in Postgres, caches them in Redis (or returns cached data if available).

    - GET /characters → Returns characters from cache or DB with pagination and sorting (id or name, ascending/descending).

    - GET /healthcheck → Verifies DB and Redis connectivity, returns ok if both are healthy, otherwise 503 error.
- **models.py**:
    - Model of a character in the DB
- **rick_client.py**:
    - __init__ / close:  Initializes an async HTTP client and provides a close() method to properly shut it down.

    - _get(url, params=None): Internal GET request that automatically retries on HTTP errors or timeouts and handles 429 rate-limit responses; returns the JSON response.

    - fetch_page(page_num: int): Fetches a single page of characters filtered by species "Human" and status "Alive," keeping only characters whose origin is Earth.

    - get_total_pages(): Fetches metadata from the API to determine the total number of pages available.

    - sem_fetch(page_num, sem): A wrapper to fetch a page while respecting a concurrency limit using asyncio.Semaphore.

    - fetch_all_pages(total_pages, concurrency_limit): Fetches all remaining pages concurrently (excluding the first page) and combines the results into a single list.

    - fetch_human_alive_earth(): Fetches the first page, then fetches all other pages concurrently (default concurrency = 8), and returns a combined list of all human characters alive on Earth

- **task.py**: 
    - Opens an async DB session and upserts each character (update if exists, insert if not).

    - Commits changes and updates the Redis cache with the latest list.

## Architecture diagram
![DrawIO diagram](./images/rick-morty-cluster.drawio.png)

## CI/CD configuration files
Currently for the ci/cd we have 2 files, one for the cluster bootsrap and another one that is the build image job. As per said before we run the jobs in a local runner, but in a real environment we will use some runners in AWS for example that will be hosting the jobs, but as per time limitation in this case local runners are a good option.


### minikube-launch.yml:
- launch-cluster: This jobs cheks if a cluster is created, if not the cluster is created
- install-applications: boostrap all the necesary secrets, crds and kustomizations

    - Ensure Minikube is running and set context: sets correct context
    Install Helm CLI: Downloads the official Helm installation script, runs it to install Helm 3, and prints the installed version to verify success.

    - Install Flux CLI: Downloads and installs the Flux CLI tool, which is used for GitOps-style Kubernetes deployments, and verifies its version.

    - Install External Secrets CRDs: Applies the External Secrets custom resource definitions so Kubernetes can manage secrets stored externally(vault).

    - Bootstrap Flux with GitHub token: Connects the cluster to a private GitHub repository using a personal access token and bootstraps Flux to automatically deploy manifests from that repository.

    - Create DockerHub secret: Creates a Kubernetes secret containing DockerHub credentials so the cluster can pull private container images, replacing any existing secret with the same name.

### build-image.yml:
- Checkout repository: Pulls the GitHub repository code into the workflow runner so Docker can access it.

- List files in workspace: Runs ls -R to display all files and folders in the workspace for debugging/verification.

- Set up Docker Buildx: Prepares Docker Buildx, an extended builder that supports multi-platform builds and advanced caching.

- Log in to Docker Hub: Authenticates to Docker Hub using stored GitHub secrets for username and password.

- Build and push Docker image: Builds a Docker image from the given Dockerfile and pushes it to Docker Hub, tagging it with the provided version.

In a future some jobs to automatically boostrap vault, or uploads the chart to a harbor instance would be nice.

### Evidence of a successful GitHub Actions run
![launch cluster](./images/image-1.png)
![build image](./images/image-2.png)

## API documentation
```sh
openapi: 3.0.0
info:
  title: Rick Filter Service API
  version: 1.0.0
  description: API to fetch, store, and list human characters from Rick & Morty API, with healthcheck.
servers:
  - url: https://ram.prod.akamai.com
    description: Production server

paths:
  /healthcheck:
    get:
      summary: Check service health
      description: Returns the health status of the service, database, and Redis cache.
      responses:
        '200':
          description: Service is healthy
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    example: "ok"
                  details:
                    type: object
                    properties:
                      database:
                        type: boolean
                        example: true
                      redis:
                        type: boolean
                        example: true
        '503':
          description: Service is unhealthy
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    example: "error"
                  details:
                    type: object
                    properties:
                      database:
                        type: boolean
                        example: false
                      redis:
                        type: boolean
                        example: true

  /fetch-and-store:
    post:
      summary: Fetch human characters and store in DB/cache
      description: Fetches alive human characters from Rick & Morty API, stores them in Postgres, and caches results. Can force refresh with query parameter.
      parameters:
        - in: query
          name: force
          schema:
            type: boolean
            default: false
          description: Force refresh even if cached
      responses:
        '200':
          description: Characters fetched and stored
          content:
            application/json:
              schema:
                type: object
                properties:
                  from_cache:
                    type: boolean
                    example: false
                  count:
                    type: integer
                    example: 10
        '502':
          description: External API or network error
          content:
            application/json:
              schema:
                type: object
                properties:
                  detail:
                    type: string
                    example: "Failed to fetch characters"

  /characters:
    get:
      summary: List characters from cache or DB
      description: Returns cached or database characters, supports pagination and sorting.
      parameters:
        - in: query
          name: page
          schema:
            type: integer
            minimum: 1
            default: 1
          description: Page number
        - in: query
          name: limit
          schema:
            type: integer
            minimum: 1
            maximum: 1000
            default: 1000
          description: Number of items per page
        - in: query
          name: sort_by
          schema:
            type: string
            enum: ["id", "name"]
            default: "id"
          description: Field to sort by
        - in: query
          name: order
          schema:
            type: string
            enum: ["asc", "desc"]
            default: "asc"
          description: Sort order
      responses:
        '200':
          description: List of characters
          content:
            application/json:
              schema:
                type: object
                properties:
                  page:
                    type: integer
                    example: 1
                  limit:
                    type: integer
                    example: 10
                  total:
                    type: integer
                    example: 100
                  results:
                    type: array
                    items:
                      type: object
                      properties:
                        id:
                          type: integer
                          example: 1
                        name:
                          type: string
                          example: "Rick Sanchez"
                        status:
                          type: string
                          example: "Alive"
                        species:
                          type: string
                          example: "Human"
                        origin:
                          type: string
                          example: "Earth"
                        location:
                          type: string
                          example: "Earth"
                        image:
                          type: string
                          example: "https://rickandmortyapi.com/api/character/avatar/1.jpeg"
                        url:
                          type: string
                          example: "https://rickandmortyapi.com/api/character/1"

```

## Pending stuff
- Sidecar for logging
- Monitoring stuff(grafana, prometheus, api endpoint)
- limits and requests in all helm releases
- better security context in all helm releases
- deployment of harbor as a image/chart registry


## Future improvements
- Better security in general
- Create another cluster for vault PKI and harbor registry
- boostrap job to ensures a cluster can boostrap completly automatically(vault config, vault backups, authenticacion)
- better resource usage (request/limits)
- better CRDs management
- Workflow improvements(environment creation)
- in this case argoCD may be better than Flux