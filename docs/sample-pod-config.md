# Pod Configuration

A Pod is the smallest deployable unit in Kubernetes. It represents a single instance of a running process in your cluster.

## Basic Pod Example

Here's a simple Pod configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: my-pod
  labels:
    app: my-app
spec:
  containers:
  - name: my-container
    image: nginx:1.14.2
    ports:
    - containerPort: 80
```

## Pod Lifecycle

Pods go through several phases during their lifecycle:

1. **Pending**: The Pod has been accepted by the Kubernetes system, but one or more of the containers has not been set up and made ready to run.
2. **Running**: The Pod has been bound to a node, and all of the containers have been created.
3. **Succeeded**: All containers in the Pod have terminated in success, and will not be restarted.
4. **Failed**: All containers in the Pod have terminated, and at least one container has terminated in failure.

## Resource Management

### Resource Requests and Limits

You can specify resource requests and limits for containers:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: resource-demo
spec:
  containers:
  - name: demo-container
    image: nginx
    resources:
      requests:
        memory: "64Mi"
        cpu: "250m"
      limits:
        memory: "128Mi"
        cpu: "500m"
```

## Environment Variables

You can set environment variables for containers in several ways:

### Using env field

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: env-demo
spec:
  containers:
  - name: env-demo-container
    image: nginx
    env:
    - name: DEMO_GREETING
      value: "Hello from the environment"
    - name: DEMO_FAREWELL
      value: "Such a sweet sorrow"
```

### Using ConfigMap

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: configmap-demo-pod
spec:
  containers:
  - name: test-container
    image: nginx
    envFrom:
    - configMapRef:
        name: special-config
```

## Pod Security

### Security Context

You can set security contexts for pods and containers:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: security-context-demo
spec:
  securityContext:
    runAsUser: 1000
    runAsGroup: 3000
    fsGroup: 2000
  containers:
  - name: sec-ctx-demo
    image: nginx
    securityContext:
      allowPrivilegeEscalation: false
      runAsNonRoot: true
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
```

## Troubleshooting Pods

### Common Issues

| Issue | Description | Solution |
|-------|-------------|----------|
| ImagePullBackOff | Cannot pull container image | Check image name and registry access |
| CrashLoopBackOff | Container keeps crashing | Check container logs and configuration |
| Pending | Pod cannot be scheduled | Check resource requests and node capacity |

### Debugging Commands

```bash
# Get pod status
kubectl get pods

# Describe pod details
kubectl describe pod <pod-name>

# View pod logs
kubectl logs <pod-name>

# Execute command in pod
kubectl exec -it <pod-name> -- /bin/bash
```

## Best Practices

1. **Use Deployments**: Instead of creating Pods directly, use Deployments for better management
2. **Set Resource Limits**: Always specify resource requests and limits
3. **Use Health Checks**: Implement readiness and liveness probes
4. **Security**: Run containers as non-root when possible
5. **Monitoring**: Set up proper logging and monitoring

## References

- [Kubernetes Pod Documentation](https://kubernetes.io/docs/concepts/workloads/pods/)
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
