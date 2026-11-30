# MNT Operational Domain Explorer

The explorer shows how a silicon dangling bond (SiDB) logic gate responds to changes in the material it is built on. At each sampled combination of physical parameters, it checks the gate against a target Boolean function. The combinations where the gate produces the expected output for every input pattern form its **operational domain**.

## Launch the explorer

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run the following in a desktop session.

```sh
git clone https://github.com/cda-tum/mnt-opdom-explorer.git
cd mnt-opdom-explorer
uv run --locked mnt-ode
```

The checkout includes an OR gate you can simulate immediately. Follow the walkthrough to run a sweep and inspect the charge states.

```{toctree}
:maxdepth: 2

guide
```
