# MNIST gradient-estimation ablation

- Sweep: `table4_mse_sweep`
- Uncertainty: SEM across seeds
- Plotted method LRs are selected by maximum mean final evaluation reward
- Overall metrics exclude the action layer
- Incomplete settings excluded: none

## Learning-rate selection

| Method | Reward-best LR | Squared-L2-best LR | Final reward | Final squared L2 error |
| --- | --- | --- | --- | --- |
| Backprop | none | none | 0.6028 | 0.3506 |
| SG fresh ×10 | 1e-5 | 1e-5 | 0.8381 | 0.005424 |
| SG fresh ×5 | 1e-5 | 1e-5 | 0.8153 | 0.005619 |
| SG same batch | 1e-5 | 1e-5 | 0.5075 | 0.008071 |

## Final overall results at reward-selected LRs

| Method | SG LR | Reward | Policy entropy | Squared L2 error | Cosine | Sign agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Backprop | none | 0.6028 ± 0.012 | 0.5825 ± 0.027 | 0.3506 ± 0.047 | 0.008401 ± 0.0051 | 0.502 ± 0.0012 |
| SG fresh ×10 | 1e-5 | 0.8381 ± 0.0083 | 0.2888 ± 0.017 | 0.005424 ± 0.00046 | 0.08389 ± 0.047 | 0.5197 ± 0.01 |
| SG fresh ×5 | 1e-5 | 0.8153 ± 0.0046 | 0.3231 ± 0.012 | 0.005619 ± 7.2e-05 | 0.01843 ± 0.057 | 0.5045 ± 0.013 |
| SG same batch | 1e-5 | 0.5075 ± 0.055 | 0.457 ± 0.048 | 0.008071 ± 0.00025 | -0.003025 ± 0.012 | 0.4991 ± 0.0051 |

## Final per-layer results at reward-selected LRs

| Method | Scope | Squared L2 error | Cosine | Sign agreement |
| --- | --- | --- | --- | --- |
| Backprop | layer_0 | 0.2993 ± 0.04 | 0.008538 ± 0.0055 | 0.5043 ± 0.0034 |
| Backprop | layer_1 | 0.02082 ± 0.0026 | 0.008994 ± 0.0043 | 0.5016 ± 0.00073 |
| Backprop | layer_2 | 0.01242 ± 0.0016 | 0.007379 ± 0.0031 | 0.5015 ± 0.00081 |
| Backprop | layer_3 | 0.00941 ± 0.0012 | 0.005905 ± 0.0029 | 0.5014 ± 0.00096 |
| Backprop | layer_4 | 0.008666 ± 0.0012 | 0.005249 ± 0.0028 | 0.5013 ± 0.0012 |
| Backprop | action | 0.1877 ± 0.031 | 0.003042 ± 0.0047 | 0.5001 ± 0.0019 |
| SG fresh ×10 | layer_0 | 0.00163 ± 0.00039 | 0.1043 ± 0.059 | 0.5396 ± 0.025 |
| SG fresh ×10 | layer_1 | 0.0001694 ± 2.7e-05 | 0.09058 ± 0.047 | 0.5225 ± 0.011 |
| SG fresh ×10 | layer_2 | 0.0003482 ± 4.7e-05 | 0.07302 ± 0.042 | 0.5198 ± 0.012 |
| SG fresh ×10 | layer_3 | 0.0008986 ± 5.6e-05 | 0.03043 ± 0.036 | 0.5073 ± 0.011 |
| SG fresh ×10 | layer_4 | 0.002377 ± 0.00023 | 0.03482 ± 0.019 | 0.5091 ± 0.0062 |
| SG fresh ×10 | action | 0.203 ± 0.024 | 0.005211 ± 0.0087 | 0.5043 ± 0.00095 |
| SG fresh ×5 | layer_0 | 0.001713 ± 0.00016 | 0.02319 ± 0.083 | 0.5075 ± 0.039 |
| SG fresh ×5 | layer_1 | 0.0001823 ± 8.6e-06 | 0.02295 ± 0.041 | 0.5055 ± 0.0082 |
| SG fresh ×5 | layer_2 | 0.0004255 ± 2.6e-05 | 0.0295 ± 0.026 | 0.5088 ± 0.0067 |
| SG fresh ×5 | layer_3 | 0.0009594 ± 2.7e-05 | -0.009152 ± 0.016 | 0.4966 ± 0.0058 |
| SG fresh ×5 | layer_4 | 0.002338 ± 0.00027 | 0.0157 ± 0.018 | 0.5038 ± 0.0059 |
| SG fresh ×5 | action | 0.1724 ± 0.026 | 0.01445 ± 0.0073 | 0.5047 ± 0.0022 |
| SG same batch | layer_0 | 0.002134 ± 0.00042 | -0.009754 ± 0.021 | 0.4817 ± 0.018 |
| SG same batch | layer_1 | 0.0002581 ± 1.7e-05 | 0.02551 ± 0.014 | 0.5064 ± 0.0054 |
| SG same batch | layer_2 | 0.0007843 ± 0.00011 | 0.03726 ± 0.017 | 0.5097 ± 0.0034 |
| SG same batch | layer_3 | 0.001747 ± 0.00018 | -0.006757 ± 0.029 | 0.4952 ± 0.013 |
| SG same batch | layer_4 | 0.003148 ± 0.00046 | 0.01754 ± 0.041 | 0.5022 ± 0.0089 |
| SG same batch | action | 0.2367 ± 0.049 | -0.002823 ± 0.011 | 0.5034 ± 0.0031 |
