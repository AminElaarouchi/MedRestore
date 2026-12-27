pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15', artifactNumToKeepStr: '10'))
    }

    parameters {
        booleanParam(
            name: 'BUILD_IMAGES',
            defaultValue: true,
            description: 'Construire les images Docker de la stack MedRestore (compose.yaml).'
        )
        booleanParam(
            name: 'DEPLOY_STACK',
            defaultValue: true,
            description: 'Déployer la stack MedRestore localement via Docker Compose.'
        )
        booleanParam(
            name: 'RUN_ML_TESTS',
            defaultValue: false,
            description: 'Installer PyTorch CPU et exécuter aussi test_data_and_models & test_resume (plus long).'
        )
        booleanParam(
            name: 'INSTALL_TORCH',
            defaultValue: false,
            description: 'Installer PyTorch CPU dans l\'image Docker inference (sinon mode fixture léger).'
        )
        booleanParam(
            name: 'FIXTURE_MODE',
            defaultValue: true,
            description: 'Démarrer le service inference en mode fixture déterministe.'
        )
        booleanParam(
            name: 'RUN_SONAR',
            defaultValue: false,
            description: 'Exécuter l\'analyse qualité SonarQube sur le backend Maven (nécessite compose.sonarqube.yaml et credential sonar-token).'
        )
    }

    environment {
        COMPOSE_PROJECT_NAME    = 'medrestore'
        COMPOSE_FILE            = 'compose.yaml'
        DOCKER_BUILDKIT         = '1'
        COMPOSE_DOCKER_CLI_BUILD = '1'
        MAVEN_OPTS              = '-Dmaven.repo.local=/var/cache/m2/repository'
        npm_config_cache        = '/var/cache/npm'
        PIP_CACHE_DIR           = '/var/cache/pip'
        VENV_DIR                = "${WORKSPACE}/.ci-venv"
        BUILD_IMAGES            = "${params.BUILD_IMAGES == false ? 'false' : 'true'}"
        DEPLOY_STACK            = "${params.DEPLOY_STACK == false ? 'false' : 'true'}"
        RUN_ML_TESTS            = "${params.RUN_ML_TESTS == true ? 'true' : 'false'}"
        INSTALL_TORCH           = "${params.INSTALL_TORCH == true ? 'true' : 'false'}"
        FIXTURE_MODE            = "${params.FIXTURE_MODE == false ? 'false' : 'true'}"
        RUN_SONAR               = "${params.RUN_SONAR == true ? 'true' : 'false'}"
        SONAR_HOST_URL          = 'http://sonarqube:9000'
    }

    stages {
        stage('Pre-flight') {
            steps {
                sh '''
                    set -eu
                    echo "=== MedRestore Smart CI/CD Pre-flight ==="
                    git rev-parse --short HEAD || true
                    java -version
                    mvn -version | head -n 1
                    node -v
                    npm -v
                    python --version
                    docker --version
                    docker compose version
                    test -f compose.yaml
                    test -f backend/pom.xml
                    test -f frontend/package-lock.json
                    test -f ai/serving/requirements.txt
                    test -x infrastructure/jenkins/verify-stack.sh || chmod +x infrastructure/jenkins/verify-stack.sh
                '''
            }
        }

        stage('Validate Contracts & Syntax') {
            steps {
                sh '''
                    set -eu
                    python -B -m tools.validate_contracts
                    python -B -m tools.validate_sprint_design
                    python -m compileall -q ai tools
                '''
            }
        }

        stage('CI Checks') {
            parallel {
                stage('Backend (Maven JDK 21)') {
                    steps {
                        sh '''
                            set -eu
                            mvn -B -ntp -f backend/pom.xml verify
                        '''
                    }
                }

                stage('Frontend (React / TypeScript / Vite)') {
                    steps {
                        sh '''
                            set -eu
                            npm --prefix frontend ci --no-audit --no-fund
                            npm --prefix frontend run build
                        '''
                    }
                }

                stage('AI Serving & Primitives (Python 3.12)') {
                    steps {
                        sh '''
                            set -eu
                            rm -rf "${VENV_DIR}"
                            python3.12 -m venv "${VENV_DIR}"
                            "${VENV_DIR}/bin/pip" install --disable-pip-version-check \
                                -r ai/serving/requirements.txt httpx==0.28.1
                            "${VENV_DIR}/bin/python" -m unittest \
                                ai.tests.test_primitives \
                                ai.tests.test_serving \
                                -v

                            if [ "${RUN_ML_TESTS}" = "true" ]; then
                                echo "Installing PyTorch CPU for full ML test suite..."
                                "${VENV_DIR}/bin/pip" install --disable-pip-version-check \
                                    --index-url https://download.pytorch.org/whl/cpu \
                                    torch==2.7.1
                                "${VENV_DIR}/bin/python" -m unittest \
                                    ai.tests.test_data_and_models \
                                    ai.tests.test_resume \
                                    -v
                            fi
                        '''
                    }
                }
            }
        }

        stage('SonarQube Analysis') {
            when {
                expression { env.RUN_SONAR == 'true' }
            }
            steps {
                withCredentials([string(credentialsId: 'sonar-token', variable: 'SONAR_TOKEN')]) {
                    sh '''
                        set -eu
                        mvn -B -ntp -f backend/pom.xml \
                            org.sonarsource.scanner.maven:sonar-maven-plugin:sonar \
                            -Dsonar.projectKey=medrestore-backend \
                            -Dsonar.projectName="MedRestore Smart Backend" \
                            -Dsonar.host.url="${SONAR_HOST_URL}" \
                            -Dsonar.token="${SONAR_TOKEN}"
                    '''
                }
            }
        }

        stage('Build Docker Images') {
            when {
                expression { env.BUILD_IMAGES == 'true' }
            }
            steps {
                sh '''
                    set -eu
                    INSTALL_TORCH="${INSTALL_TORCH}" FIXTURE_MODE="${FIXTURE_MODE}" \
                        docker compose -f "${COMPOSE_FILE}" build
                '''
            }
        }

        stage('Deploy Stack') {
            when {
                expression { env.DEPLOY_STACK == 'true' }
            }
            steps {
                sh '''
                    set -eu
                    INSTALL_TORCH="${INSTALL_TORCH}" FIXTURE_MODE="${FIXTURE_MODE}" \
                        docker compose -f "${COMPOSE_FILE}" up -d --remove-orphans
                '''
            }
        }

        stage('Post-Deploy Verification') {
            when {
                expression { env.DEPLOY_STACK == 'true' }
            }
            steps {
                sh '''
                    set -eu
                    sh infrastructure/jenkins/verify-stack.sh
                '''
            }
        }
    }

    post {
        always {
            sh '''
                rm -rf "${VENV_DIR}"
                rm -f "${WORKSPACE}/ci-summary.txt"
                {
                    echo "Project: MedRestore Smart"
                    echo "Build: ${BUILD_NUMBER:-local}"
                    echo "Commit: $(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
                    echo "BUILD_IMAGES=${BUILD_IMAGES}"
                    echo "DEPLOY_STACK=${DEPLOY_STACK}"
                    echo "RUN_ML_TESTS=${RUN_ML_TESTS}"
                    echo "INSTALL_TORCH=${INSTALL_TORCH}"
                    echo "FIXTURE_MODE=${FIXTURE_MODE}"
                    echo "RUN_SONAR=${RUN_SONAR}"
                } > "${WORKSPACE}/ci-summary.txt"
            '''
            archiveArtifacts artifacts: 'ci-summary.txt', allowEmptyArchive: true
        }
        success {
            echo 'MedRestore CI/CD pipeline succeeded.'
        }
        failure {
            sh '''
                if [ "${DEPLOY_STACK}" = "true" ]; then
                    docker compose -f "${COMPOSE_FILE}" ps || true
                    docker compose -f "${COMPOSE_FILE}" logs --tail=40 || true
                fi
            '''
            echo 'MedRestore CI/CD pipeline failed. Check stage logs above.'
        }
    }
}
