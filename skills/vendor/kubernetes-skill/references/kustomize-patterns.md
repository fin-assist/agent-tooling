# Kustomize Patterns

> When applying environment-specific customization or overlay-based configuration
> to Kubernetes manifests, follow these patterns. Default security posture is PSS
> "restricted" profile.

---

## Directory Structure

```
app/
  base/
    kustomization.yaml
    deployment.yaml
    service.yaml
    namespace.yaml
  overlays/
    dev/
      kustomization.yaml
      replica-patch.yaml
    staging/
      kustomization.yaml
    production/
      kustomization.yaml
      resource-patch.yaml
      hpa.yaml
  components/
    monitoring/
      kustomization.yaml
      servicemonitor.yaml
```

## kustomization.yaml Required Fields

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - deployment.yaml
  - service.yaml
```

Every kustomization.yaml must declare `apiVersion`, `kind`, and `resources` (or `bases` in legacy usage, but prefer `resources`).

## Common Transformers

```yaml
# Prefix/suffix all resource names
namePrefix: prod-
nameSuffix: -v2

# Add labels to all resources and their selectors
commonLabels:
  app.kubernetes.io/part-of: my-platform
  environment: production

# Add annotations to all resources
commonAnnotations:
  team: platform-eng

# Set namespace on all resources
namespace: production
```

## Patches

### Strategic Merge Patch

Use when you want to merge into an existing structure. Good for adding or overriding specific fields.

```yaml
# kustomization.yaml
patches:
  - path: resource-patch.yaml

# resource-patch.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: my-app
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              memory: 1Gi
```

### JSON Patch

Use when you need to add, remove, or replace at a specific path. Required for array element manipulation.

```yaml
# kustomization.yaml
patches:
  - target:
      kind: Deployment
      name: my-app
    patch: |-
      - op: add
        path: /spec/template/spec/containers/0/env/-
        value:
          name: LOG_LEVEL
          value: "debug"
      - op: replace
        path: /spec/replicas
        value: 5
```

## ConfigMap and Secret Generators

```yaml
configMapGenerator:
  - name: app-config
    literals:
      - LOG_LEVEL=info
      - DB_HOST=postgres.default.svc
  - name: app-scripts
    files:
      - scripts/init.sh

secretGenerator:
  - name: db-credentials
    literals:
      - username=admin
      - password=changeme
    type: kubernetes.io/basic-auth
```

Generators append a content hash to the name automatically, enabling rolling updates on config changes.

## Components

Reusable cross-cutting features that can be included in any overlay:

```yaml
# components/monitoring/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1alpha1
kind: Component

resources:
  - servicemonitor.yaml

patches:
  - target:
      kind: Deployment
    patch: |-
      - op: add
        path: /spec/template/metadata/annotations/prometheus.io~1scrape
        value: "true"
```

Include in an overlay:

```yaml
# overlays/production/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
components:
  - ../../components/monitoring
```

## Image Transformer

```yaml
images:
  - name: my-app
    newName: ghcr.io/org/my-app
    newTag: "v1.4.2"
  - name: sidecar
    newName: ghcr.io/org/sidecar
    digest: sha256:abcdef1234567890
```

Prefer `digest` over `newTag` in production for immutable references.

## When to Use Kustomize vs Helm

| Scenario | Kustomize | Helm |
|---|---|---|
| Environment-specific overlays on static manifests | Preferred | Overkill |
| Complex parameterization with many knobs | Awkward | Preferred |
| CRDs and operator-managed resources | Good fit | Good fit |
| Third-party chart consumption | Cannot | Required |
| Simple internal services with 2-3 envs | Preferred | Acceptable |
| Shared library of templates | Not supported | Library charts |

## Production Overlay Example

```yaml
# overlays/production/kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - ../../base
  - hpa.yaml

namespace: production

commonLabels:
  environment: production

patches:
  - path: resource-patch.yaml

configMapGenerator:
  - name: app-config
    behavior: merge
    literals:
      - LOG_LEVEL=warn
      - ENABLE_DEBUG=false

images:
  - name: my-app
    newName: ghcr.io/org/my-app
    newTag: "v2.1.0"
```

## LLM Mistake Checklist

1. **Used `bases:` instead of `resources:`** -- `bases` is deprecated; always use `resources` for base references.
2. **Strategic merge patch missing `name` in metadata** -- Kustomize cannot match the patch to a resource without it.
3. **commonLabels applied to resources with immutable selectors** -- breaks Deployments on update because `spec.selector.matchLabels` is immutable after creation.
4. **Forgot content hash in Secret/ConfigMap references** -- hardcoded name in Deployment envFrom does not match generated name with hash suffix.
5. **JSON patch with wrong array index** -- use `/-` to append, explicit index to target a known position.
6. **Component declared with wrong apiVersion** -- components use `v1alpha1`, not `v1beta1`.
7. **Relative path wrong in overlay** -- must point to the directory containing kustomization.yaml, not individual files.
8. **Missing `behavior: merge` on generator overlay** -- creates a new ConfigMap instead of merging with the base one.

---

## Проверки для `fin-assist/infra` (FIN-562)

Локальная адаптация: общие правила выше дополняются проверками итоговых манифестов
production-оверлеев `overlays/**`. Результат сборки (`kustomize build`) и server-side dry-run
берите из штатного CI ([prod.yml](../../../../../.github/workflows/prod.yml), job `prod_k3d`);
в среде ревьюера `kustomize build`/`kubectl` над деревом PR не запускаются, подключение к
действующему кластеру запрещено.

### Цели и порядок патчей

В каждом затронутом оверлее проверьте `patches`/`patchesStrategicMerge`/`patchesJson6902`
в `kustomization.yaml`:

- каждая цель (`target.kind`, `target.name`, `target.namespace`) однозначно находит ровно
  один объект итогового манифеста; патч без `target` с телом strategic-merge должен содержать
  `metadata.name`, иначе Kustomize не сопоставит его с ресурсом;
- порядок применения патчей и `configMapGenerator`/`secretGenerator` даёт предсказуемый
  результат (поздний patch перекрывает ранний; `behavior: merge` на оверлее дополняет базу,
  а отсутствие `behavior` создаёт новый объект);
- патчи не меняют неизменяемые поля (например, `spec.selector.matchLabels` Deployment) —
  это ломает rollout.

### Селекторы Deployment, Service и NetworkPolicy

Сверьте согласованность селекторов в итоговом манифесте каждого затронутого оверлея:

- `Deployment.spec.selector.matchLabels` — подмножество `spec.template.metadata.labels`:
  каждая пара селектора есть в метках шаблона, дополнительные метки Pod допустимы (иначе API
  отклонит Deployment с `selector does not match template labels`);
- `Service.spec.selector` задан по меткам подов (не по имени), и все его пары есть в метках
  шаблона целевого Deployment (подмножество, а не равенство);
- `NetworkPolicy.spec.podSelector` и правила `from`/`to` покрывают заявленные границы
  (например, SG/порты observability, приватные адреса узлов), без расширения до `0.0.0.0/0`
  сверх согласованного.

`commonLabels` всегда добавляет метки и в селекторы (`Deployment.spec.selector.matchLabels`,
`Service.spec.selector`, `NetworkPolicy.spec.podSelector`) — в том числе неизменяемый
`spec.selector.matchLabels` существующего Deployment. Отдельное поле `labels:` меняет
селекторы только при `includeSelectors: true` (по умолчанию `false`). Проверьте, что общие
метки не разорвали связь селектора с подом и не изменили неизменяемый `matchLabels`.

### Ссылки на ConfigMap и Secret после преобразования имён

`configMapGenerator`/`secretGenerator` добавляют суффикс-хэш к имени (по умолчанию). В
исходниках ссылку пишут **без** хэша — Kustomize сам переписывает `configMapRef`/
`secretKeyRef`/`volumes[].configMap.name` на имя с суффиксом, если ссылка в той же сборке и
в известном ему поле. Проверьте:

- ссылка в исходнике идёт по имени генератора без хэша; жёстко вписанный хэш — дефект (он
  сломается при следующем изменении содержимого);
- ссылка из другой kustomization/Argo Application, из CRD, аргументов или env-строк (поля,
  которые Kustomize не знает без `configurations`/nameReference) не переписывается и не
  найдёт объект с хэшем — сверьте итоговый манифест;
- при `disableNameSuffixHash: true` имя стабильно, но смена содержимого не перезапускает поды.

### Смена имени или namespace: что появится и исчезнет для Argo CD

При изменении `namePrefix`/`nameSuffix`/`namespace`/имени ресурса сверьте разницу итоговых
манифестов до и после: какие объекты появляются и какие исчезают. Для Argo CD это определяет
набор ресурсов, которые контроллер создаст и, при включённом pruning, удалит. Учитывайте:

- `namespace` в `kustomization.yaml` перезаписывает namespace всех namespaced-ресурсов,
  включая заданный явно в `metadata.namespace` (у NamespaceTransformer `unsetOnly: false` по
  умолчанию). Для `subjects[].namespace` ServiceAccount в RoleBinding/ClusterRoleBinding
  NamespaceTransformer мигрирует namespace не для любого именованного SA: в Kustomize 5.8.3
  по умолчанию действует `defaultOnly` («namespace будет задан только subject'у с именем
  `default`»), если SA не входит в ресурсы текущей сборки — сверьте итоговый манифест;
- production GitOps работает с `prune:false` (см. ниже): исчезнувший из манифеста объект
  не удаляется автоматически, поэтому «потерянный» ресурс остаётся в кластере — назовите
  это в ревью, если PR переименовывает объект, а ручного удаления не запланировано.

### Ресурсы с данными: Retain и отключённый pruning

Для ресурсов с данными (PVC, тома `StatefulSet`, ConfigMap/Secret с операторским содержимым)
проверьте:

- `persistentVolumeClaimRetentionPolicy.whenDeleted: Retain` и `whenScaled: Retain` у
  `StatefulSet` (`victoria-metrics`, `victoria-logs`);
- аннотации `argocd.argoproj.io/sync-options: Prune=false,Delete=false` на PVC/ConfigMap с
  данными (например, `grafana-service-dashboards`);
- production pruning остаётся выключенным (`prune:false`) — изменение имени/namespace не
  должно переключать pruning или заменять `Retain` на `Delete`. Удаление данных —
  за рамками обычного PR и требует отдельного явного разрешения владельца (правило
  `AGENTS.md` → Production infrastructure).

### Источник

Дополнено по мотивам навыка `kustomize` из
[BagelHole/DevOps-Security-Agent-Skills](https://github.com/BagelHole/DevOps-Security-Agent-Skills),
ревизия `0365f57a079b1332f95cf26e31dd2d5332a8399f` (`devops/orchestration/kustomize/SKILL.md`),
MIT. Подробности — в [PROVENANCE.md](../../../PROVENANCE.md).
