# 5 Math

Formulas are parsed to `.arithmatex` spans and typeset by an inlined KaTeX
bundle. A literal dollar sign inside code never reaches the typesetter, as in
`$ mdoutline make examples/demo`.

## 5.1 Inline math

The energy-mass identity $E = mc^2$ mixes with running text, and so do
coefficients like $\alpha_i + \beta_i = \gamma_i$.

## 5.2 Display math

$$
\int_0^1 x^2 \, dx = \frac{1}{3}, \qquad \sum_{k=1}^{n} k = \frac{n(n+1)}{2}
$$

Matrix notation:

$$
\begin{pmatrix} a & b \\ c & d \end{pmatrix}
\begin{pmatrix} x \\ y \end{pmatrix}
=
\begin{pmatrix} ax + by \\ cx + dy \end{pmatrix}
$$
