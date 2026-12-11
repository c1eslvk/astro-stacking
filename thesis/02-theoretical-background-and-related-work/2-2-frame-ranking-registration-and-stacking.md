# 2.2 Frame ranking, registration and stacking

Lucky imaging uses differences among short exposures of the same target. A quality score orders the eligible frames, a retained percentage determines how many contribute, and registration brings corresponding features to common coordinates before combination. The choice of score depends on the target. For bright stars, Smith and colleagues ranked frames by their peak pixel value: under their low-noise conditions, a sharper stellar image concentrated more light in its central peak [@Smi09, sec. 2]. The brightest pixel on the Moon, by contrast, may belong to a bright surface feature that extends over many pixels. Resolved targets still permit selective imaging. Dantowitz and colleagues obtained images of Mercury by selecting, aligning and adding short exposures [@Dantowitz2000, pp. 2455–2456]. These examples motivate the distinction between estimating the quality of an input frame and measuring sharpness, contrast or residual noise on the finished stack.

In the planned experiment, the comparison begins with the same pool of eligible frames from a recording and uses one fixed AutoStakkert! selection method. Only the retained percentage varies within that recording. For a hypothetical pool of 5,000 eligible frames, 10% corresponds to 500 frames and 50% to 2,500. The example uses integer counts. The actual pool and any reported retained counts must be taken from processing records. The 100% stack provides a full-pool reference for that recording. It can contain both blurred and sharp contributions.

Registration estimates where a feature in one frame lies relative to the same feature in a reference image. A single translation can compensate for drift across a small field, as the profiles in the preceding figure illustrate. If different parts of an extended object move by different amounts, one shift can align one part and leave another displaced. November demonstrated a local approach on solar granulation by finding the displacement that maximized the cross-correlation with a nearby patch of a reference image [@November1986, p. 392]. A patch needs recognizable structure to constrain its displacement: translating a uniform patch produces no distinctive match. Resampling also affects measurement. If one input pixel contributes to several output pixels, its noise enters all of them. Fruchter and Hook describe this spatial correlation for one astronomical resampling method [@FruchterHook2002, sec. 7.1]. For the thesis recordings, the processing logs must identify which alignment and resampling settings were used.

To isolate the effect of frame count, consider one coordinate in a registered stack. Let $X_i$ denote the intensity contributed at that coordinate by retained frame $i$, in common linear intensity units. For $N\geq 1$ frames with finite variances, an equal-weight mean and its variance are

<a id="eq-stack"></a>

$$
\bar X_N=\frac{1}{N}\sum_{i=1}^{N}X_i,\qquad
\operatorname{Var}(\bar X_N)=\frac{1}{N^2}
\sum_{i=1}^{N}\sum_{j=1}^{N}\operatorname{Cov}(X_i,X_j).
$$
Here $\operatorname{Cov}(X_i,X_j)$ is the covariance between two frame contributions, in squared intensity units. The diagonal terms are the individual variances. This expression follows exactly for a linear mean because each input has coefficient $1/N$ [@TaylorKuyatt1994, Appendix A, eq. A-3].

If each frame has the same expected signal $\mu>0$, the same noise variance $\sigma^2>0$, and noise that is independent across frames, the off-diagonal terms vanish. The standard deviation of the mean is then $\sigma/\sqrt{N}$. Defining the signal-to-noise ratio (SNR) as expected signal divided by noise standard deviation gives

<a id="eq-snr"></a>

$$
\mathrm{SNR}(\bar X_N)=\sqrt{N}\,\frac{\mu}{\sigma}.
$$
This scaling describes repeated measurements of the same signal at one coordinate. At a narrow bright feature, including frames with a broader PSF can change the expected intensity itself. A noise estimate taken across a patch of the finished image also samples real texture and may include correlations between neighboring pixels. It measures a different quantity from the variation across exposures at a fixed coordinate [@Bal08, p. 589; @FruchterHook2002, sec. 7.1].

Reducing the retained percentage changes both which frames contribute detail and how many exposures contribute signal. Stellar lucky-imaging work describes this trade-off in terms of resolution and sensitivity [@Law06, secs. 2 and 5]. For the Moon, Jupiter and Saturn, the planned comparison will instead measure detail and estimated noise in corresponding regions of the unsharpened stacks. Differences between percentages will describe the combined effect of selection and frame count within each recording.
