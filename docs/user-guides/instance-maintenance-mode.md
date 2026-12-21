# Instance Maintenance Mode

Instances can be put on maintenance mode using [tutor-contrib-k8s-maintenance](https://github.com/open-craft/tutor-contrib-k8s-maintenance) plugin. It will override the Caddy config to route all requests to a static HTML page.
All the pods, services, ingress and certs will remain untouched, avoiding resource churning. This is especially helpful for upgrades, as it allows everything like Drydock init jobs to run without disruption.

See the plugin's documentation for usage and customization details.

## 404 pages

When an instance is being provisioned for the first time, this page will display. The default 404 page can be found in `provider-modules/harmony/ingress-404.html`.

To serve a customer file, you may change the `TF_VAR_global_404_html_path` to point to your HTML file.

Note that Grove tools run within Docker, so you'll need to place the file within a path where Grove can find it. By default your `my-cluster` directory is mounted in the `/workspace` directory in the Grove container.

What this means is, if you place your file (`404.html`) in the root of your `my-cluster` repo you can then deploy it as part of Grove by adding the variable to `cluster.yml` or to you CI/CD vars:

`TF_VAR_global_404_html_path="/workspace/404.html"`
[Redeploy the changes](../pipelines/infrastructure.md). If you try and access an instance that has not yet been provisioned, the HTML file will be rendered.

When your if your instance is ready, this page will not be rendered for any 404's, but rather the Open edX platform will render an appropriately styled page.

!!! note
    If your changes do not reflect, you might need to restart the container that serves these pages:

    ```bash
    ./kubectl rollout restart deployment -nkube-system ingress-nginx-defaultbackend
    ```

## Related Documentation

- [tutor-contrib-k8s-maintenance](https://github.com/open-craft/tutor-contrib-k8s-maintenance/tree/main) - Maintenance Tutor Plugin.
- [User Guides Overview](index.md) -  All user guides
- [Instance Configuration](../instances/configuration.md) -  Config and manifests
- [Instance Provisioning](../instances/provisioning.md) -  Instance layout and ArgoCD
- [Instances Overview](../instances/index.md) -  Instance lifecycle

## See Also

- [Auto-scaling](../instances/auto-scaling.md) -  Scaling replicas
- [Cluster Overview](../cluster/index.md) -  Cluster operations
- [Debugging](../instances/debugging.md) -  Troubleshooting
