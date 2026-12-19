# Andaaz Se on Amazon EC2

This package runs the video studio on one Ubuntu instance in your AWS account. React, FastAPI, SQLite, Strands Agents, Whisper, CLIP and FFmpeg run together. You access the studio from your Windows computer over SSH. You do not need to install Python, Node.js or the AWS CLI on Windows.

**Private demo only.** The server has no production sign-in or per-user access controls. Anyone with access to the tunnel or the server could access your cookbook. Never open the app port to the internet. For Winter Hacks, submit your public repository, YouTube video and write-up separately. The private address below only works while connected.

For Ubuntu 26.04 LTS x86_64 use [Andaaz-26.sh](Andaaz-26.sh) in place of install.sh in the SSH command below. It installs a separate Python 3.12 runtime using uv. The original install.sh targets Ubuntu 24.04 only.

## 1. Launch one server

Review available credits, pricing and your AWS budget before launch. The instance, storage, public IP and network use can incur charges. [Check your Free Tier eligibility](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html).

Open [EC2 in Mumbai](https://ap-south-1.console.aws.amazon.com/ec2/home?region=ap-south-1#Instances:) and choose **Launch instance**. Use a fresh instance with these settings.

| Setting | Recommended value |
| --- | --- |
| Name | andaaz-se |
| Image | Canonical Ubuntu Server 24.04 LTS, 64-bit x86 / amd64 |
| Size | c7i-flex.large, 2 vCPUs and 4 GiB RAM. Check availability and charges in your account. |
| Key pair | Create a new RSA key called andaaz in .pem format. Keep the downloaded private key on your computer. |
| Network | Default VPC, public subnet with internet access, auto-assign public IPv4 enabled |
| Security group | New group. The only inbound rule is SSH, TCP 22, source My IP. Leave HTTP and HTTPS unchecked. Leave outbound internet available for installation. |
| Disk | 20 GiB gp3, encrypted. Check Delete on termination for a temporary demo. |
| IAM instance profile | None required. Keep IMDSv2 required. |

Wait for the instance to be running and pass its status checks. Copy its **Public IPv4 address**. Do not send anyone your private key or put it inside your Git repository.

## 2. Upload and install

From the extracted project root, run git archive --format=zip --prefix=andaaz-ec2/ -o Andaaz-Se-EC2.zip HEAD after committing your files. Keep Andaaz-Se-EC2.zip and andaaz.pem in one private folder. Open that folder in File Explorer, click the address bar, type powershell and press Enter. If ssh or scp is missing, install the Windows OpenSSH Client under Optional features.

Run these commands one at a time. Enter only the numeric IPv4 address when prompted. Check the host fingerprint before accepting your first connection. In the EC2 console, select the instance, then Actions → Monitor and troubleshoot → Get system log. Compare the corresponding entry under BEGIN SSH HOST KEY FINGERPRINTS. If they differ, stop and check the instance and address.

```powershell
$ip = Read-Host "EC2 public IPv4"
scp -i .\andaaz.pem .\Andaaz-Se-EC2.zip "ubuntu@${ip}:andaaz.zip"
ssh -i .\andaaz.pem "ubuntu@$ip" "python3 -m zipfile -e andaaz.zip . && bash andaaz-ec2/install.sh"
```

The installer uses the standard Ubuntu account's sudo privileges to install system packages and register a systemd service. It downloads Python packages and about 165 MB of verified model weights. The production React build is included. Wait for **READY** before connecting. For a failed download, correct the network issue and repeat the final command. The data directory is separate from the application.

## 3. Open the studio

```powershell
ssh -i .\andaaz.pem -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -L 127.0.0.1:8080:127.0.0.1:8000 "ubuntu@$ip"
```

The terminal may stay blank. Leave it open and visit [the studio](http://127.0.0.1:8080/studio) in Chrome or Edge. The laptop forwards its loopback port 8080 to the server's loopback port 8000. Neither port needs a security group rule.

1. Choose **Try sample**. The test video uses illustrated cooking scenes and synthetic narration.
2. Under **AWS workflow**, look for five completed nodes, EC2 disk, Whisper and CLIP. The EC2 label reflects the hosting configuration. Confirm the running instance separately in your AWS console.
3. Open **Cook along**. Check the milk quantity and the cardamom prompt, save an edit and reload.
4. Use personal recordings only with the cook's permission. They are transferred to AWS and kept on the instance's disk. Avoid private recordings for a public demo.

The [health endpoint](http://127.0.0.1:8080/api/health) should show true for ec2_hosted, local_models and ffmpeg_available. The legacy mode field reads demo because this path uses CPU models on the EC2 server. The Strands graph and video inference really execute there. S3, Amazon Transcribe and Amazon Bedrock are separate integrations, disabled in this service. No AWS access keys are required. The older audio and photo demos use simulations.

## 4. Reconnect, troubleshoot or clean up

- **Reconnect.** In the same folder run the first command to set $ip again, then run just the tunnel command. After stopping and starting EC2, copy its current IPv4 address. For a changed home network, update the single SSH rule to the current My IP.
- **Permission denied.** Check the user is ubuntu, the correct key is selected and its file is readable only by your Windows user. Never disable host checks. 
- **No connection.** Check both status checks, the public IP, the subnet route to an internet gateway, SSH inbound access and the local network. If port 8080 is busy, close the program already using it. The allowed browser origins use port 8080.
- **Service logs.** Open another PowerShell in the key folder and set $ip again. Use these commands. Keep logs private.

```powershell
ssh -i .\andaaz.pem "ubuntu@$ip" "sudo systemctl status andaaz-se --no-pager"
ssh -i .\andaaz.pem "ubuntu@$ip" "sudo journalctl -u andaaz-se -n 40 --no-pager"
ssh -i .\andaaz.pem "ubuntu@$ip" "sudo systemctl restart andaaz-se"
```

Press Ctrl+C to close the SSH connection. This leaves EC2 running. For a break, stop the instance in the console. Attached disks still incur storage charges. When finished, export anything needed, terminate the demo instance and check for retained EBS volumes, snapshots and addresses. Termination can permanently delete recordings and recipes.

## Package details

The installer puts the application in /opt/andaaz-se. The service uses a dynamic, unprivileged system user and stores its database and media in /var/lib/andaaz-se. Incoming HTTP is restricted to loopback and the expected browser origin. The app is configured for single-user private access. Do not publish this SSH endpoint or place a public reverse proxy in front of it without adding proper authentication, HTTPS, authorization and data protection.

The archive includes the deployment source code, compiled UI, [credits](CREDITS.md), [dependency notices](docs/licenses/frontend.txt), [installer](install.sh) and [service unit](andaaz-se.service). For changes to the React source, rebuild frontend/dist with npm ci and npm run build before packaging. Keep private keys, credentials, private recordings and installed packages outside any archive you distribute.

This package passed 43 Python tests, nine frontend tests, a production build and a browser exercise in a local Linux environment using the EC2 configuration. The installation script passed bash syntax checks and the unit passed systemd-analyze verify. Run the health checks on each new instance.

## References

- [Launch an EC2 instance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/EC2_GetStarted.html)
- [Key permissions and host fingerprints](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connection-prereqs-general.html)
- [EC2 SSH connections](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-linux-inst-ssh.html)
- [Instance states and billing](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html)
- [Public IPv4 prices](https://aws.amazon.com/vpc/pricing/)
