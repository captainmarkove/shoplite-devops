// ShopLite CI/CD pipeline: GitHub -> build -> tests -> DockerHub -> Minikube -> monitoring -> cleanup
def SERVICES = ['frontend', 'product-service', 'order-service']

pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    triggers {
        githubPush()
    }

    parameters {
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '20',
               description: 'Verification window (minutes) before the cleanup stage removes everything')
        booleanParam(name: 'RUN_LOAD_EVALUATION', defaultValue: true,
                     description: 'Run the Locust workload phases and the HPA observation')
    }

    environment {
        DOCKERHUB_USER = 'b0g3y'
        APP_VERSION    = '1.0'
        NEXT_VERSION   = '1.1'
        IMAGE_TAG      = "${APP_VERSION}.${BUILD_NUMBER}"
        NEXT_TAG       = "${NEXT_VERSION}.${BUILD_NUMBER}"
        PATH           = "/var/lib/jenkins/bin:${env.PATH}"
    }

    stages {
        stage('Code Fetch') {
            steps {
                script {
                    def scmVars = checkout scm
                    env.GIT_BRANCH = scmVars.GIT_BRANCH
                    env.GIT_COMMIT = scmVars.GIT_COMMIT
                }
                sh '''
                    echo "Repository : $(git config --get remote.origin.url)"
                    echo "Branch     : ${GIT_BRANCH}"
                    echo "Commit     : $(git log -1 --pretty='%h %s (%an, %ad)' --date=format:'%Y-%m-%d %H:%M')"
                    echo "Checkout   : $(git status --short --branch | head -1)"
                    echo "Changed    : $(git status --porcelain | wc -l) uncommitted files (clean checkout)"
                    echo "Contents   :"; ls -1
                '''
            }
        }

        stage('Code Build') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                script {
                    for (svc in SERVICES) {
                        dir("services/${svc}") {
                            echo "---------- Building ${svc} ----------"
                            sh '''
                                python -m venv .venv
                                .venv/bin/pip install -q --upgrade pip
                                .venv/bin/pip install -q -r requirements.txt
                                .venv/bin/pip check
                                .venv/bin/python -m compileall -q app.py
                                INIT_DB=0 .venv/bin/python -c "import app; print('import OK:', app.app.name)"
                            '''
                        }
                    }
                }
            }
            post {
                failure { echo 'Build failed: the remaining stages are skipped.' }
            }
        }

        stage('Unit Testing') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                script {
                    for (svc in SERVICES) {
                        dir("services/${svc}") {
                            echo "---------- Unit tests: ${svc} ----------"
                            sh """
                                .venv/bin/pip install -q pytest==8.4.2
                                .venv/bin/python -m pytest tests -v --junitxml=${WORKSPACE}/reports/unit/${svc}.xml
                            """
                        }
                    }
                }
            }
            post {
                always { junit testResults: 'reports/unit/*.xml', allowEmptyResults: true }
                failure { echo 'Unit tests failed: images are not built or deployed.' }
            }
        }

        stage('Docker Image Creation') {
            steps {
                script {
                    docker.withRegistry('https://index.docker.io/v1/', 'dockerhub-credentials') {
                        for (svc in SERVICES) {
                            def image = docker.build("${DOCKERHUB_USER}/shoplite-${svc}:${IMAGE_TAG}",
                                                     "--build-arg APP_VERSION=${APP_VERSION} services/${svc}")
                            image.push()
                            image.push('latest')
                        }
                        // Next frontend release, used by the rolling update stage
                        def next = docker.build("${DOCKERHUB_USER}/shoplite-frontend:${NEXT_TAG}",
                                                "--build-arg APP_VERSION=${NEXT_VERSION} services/frontend")
                        next.push()
                    }
                }
                sh 'docker images --format "table {{.Repository}}\\t{{.Tag}}\\t{{.Size}}" | grep -E "REPOSITORY|shoplite"'
            }
        }

        stage('Functional Testing') {
            steps {
                sh "bash scripts/functional_tests.sh ${IMAGE_TAG}"
            }
            post {
                always {
                    junit testResults: 'reports/functional/functional-junit.xml', allowEmptyResults: true
                    archiveArtifacts artifacts: 'reports/functional/**', allowEmptyArchive: true
                    publishHTML(target: [reportDir: 'reports/functional', reportFiles: 'functional-report.html',
                                         reportName: 'Selenium Functional Report', keepAll: true,
                                         alwaysLinkToLastBuild: true, allowMissing: true])
                    sh 'bash scripts/functional_teardown.sh'
                }
                failure { echo 'Functional tests failed: see the screenshots in reports/functional/screenshots.' }
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                sh "bash scripts/k8s_deploy.sh ${IMAGE_TAG}"
            }
        }

        stage('Prometheus/Grafana Monitoring') {
            steps {
                sh 'bash scripts/monitoring_deploy.sh'
            }
        }

        stage('Autoscaling and Load Evaluation') {
            when { expression { params.RUN_LOAD_EVALUATION } }
            steps {
                sh 'bash scripts/load_evaluation.sh'
            }
            post {
                always { archiveArtifacts artifacts: 'reports/load/**', allowEmptyArchive: true }
            }
        }

        stage('Fault Tolerance and Recovery') {
            steps {
                sh 'bash scripts/fault_tolerance.sh'
            }
        }

        stage('Rolling Update') {
            steps {
                sh "bash scripts/rolling_update.sh ${NEXT_TAG}"
            }
            post {
                always { archiveArtifacts artifacts: 'reports/k8s/**', allowEmptyArchive: true }
            }
        }

        stage('Cleanup') {
            steps {
                script {
                    try {
                        timeout(time: params.CLEANUP_DELAY_MINUTES as Integer, unit: 'MINUTES') {
                            input message: "Application and monitoring are live for verification. Clean up now?",
                                  ok: 'Clean up now'
                        }
                    } catch (err) {
                        echo "Verification window of ${params.CLEANUP_DELAY_MINUTES} minutes is over."
                    }
                }
                sh 'bash scripts/cleanup.sh'
            }
        }
    }

    post {
        always {
            echo "Build ${BUILD_NUMBER} finished with status ${currentBuild.currentResult}. Images: ${DOCKERHUB_USER}/shoplite-*:${IMAGE_TAG}"
        }
    }
}
