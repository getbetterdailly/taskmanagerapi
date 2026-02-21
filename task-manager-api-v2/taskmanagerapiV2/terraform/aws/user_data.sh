#!/bin/bash
set -e

# Update system
apt-get update
apt-get upgrade -y

# Install Java 11
apt-get install -y openjdk-11-jre-headless

# Install Docker
apt-get install -y docker.io
systemctl start docker
systemctl enable docker

# Download application JAR (from S3 or artifact repo)
# aws s3 cp s3://your-bucket/task-manager-api.jar /opt/task-manager-api.jar

# Or build from source
apt-get install -y maven git
cd /opt
git clone https://github.com/your-org/task-manager-api.git
cd task-manager-api
mvn clean package -DskipTests
cp target/task-manager-api-*.jar /opt/task-manager-api.jar

# Create systemd service
cat > /etc/systemd/system/task-manager.service <<EOF
[Unit]
Description=Task Manager API
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/opt
ExecStart=/usr/bin/java -jar /opt/task-manager-api.jar
Restart=always
RestartSec=10
Environment="SPRING_PROFILE=aws"
Environment="DB_URL=jdbc:postgresql://${db_host}:5432/${db_name}"
Environment="DB_USERNAME=${db_username}"
Environment="DB_PASSWORD=${db_password}"
Environment="REDIS_HOST=${redis_host}"
Environment="REDIS_PORT=6379"
Environment="SERVER_PORT=8080"

[Install]
WantedBy=multi-user.target
EOF

# Start service
systemctl daemon-reload
systemctl start task-manager
systemctl enable task-manager

# Install CloudWatch agent (optional)
# wget https://s3.amazonaws.com/amazoncloudwatch-agent/ubuntu/amd64/latest/amazon-cloudwatch-agent.deb
# dpkg -i amazon-cloudwatch-agent.deb
