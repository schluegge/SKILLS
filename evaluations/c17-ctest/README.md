# Qualify one C adapter without changing factory defaults

This public elapsed-time example is a workbench fixture, not a released product or a new built-in language profile. It uses CMake, [CTest](https://cmake.org/cmake/help/latest/manual/ctest.1.html), a C17 compiler and Python's standard XML reader. From this directory run `sh automation/check-c17.sh`. The build goes to a new temporary directory. Three named cases invoke the Release executable and check its exit status, standard output and standard error. Use another project's maintained test system when it already fits; for example, [Meson](https://mesonbuild.com/Unit-tests.html) has its own runner and JUnit results.

The catalogue does not require C tooling. To run both native reference checks explicitly from the catalogue root, use `python3 evaluations/check_c17_reference.py -v`. This command exits nonzero when a required tool is absent, the CMake version is below the fixture minimum, or a program check fails. No invocation means **UNEXERCISED**, not passed.

## Bind a generated project's CI

1. Keep the controller's adapter file private. For this fixture only, retain the compiler probe and its invalid-input control from the existing C adapter example. Set its project `checks` to `[["sh", "automation/check-c17.sh"]]`. Initialize with that reviewed adapter and `--offline`. The generated workflow must still refuse adapter coverage at this point.
2. Stage the reviewed project sources, tests and check script in the generated project using their relative paths here. **Do not overwrite existing owner files.** Use the same reviewed Unix toolchain on the verifier and the CI runner. CMake and CTest 4.5.2 were exercised on Linux; the CMake project minimum is not proof that other versions have identical reporting.
3. Review the project before running it: CMake inputs and test scripts execute code. In the generated project's workflow only, replace the final unbound-adapter refusal with this step. Preserve history/content checks, all existing language checks and read-only workflow permissions. Do not copy the host's recipe, credentials or protected scenarios into the repository.

   ```yaml
         - name: Check C17 behavior with the reviewed project tests
           run: sh automation/check-c17.sh
   ```

4. Verify the adapter's required commands and the public workflow mirror one another. Keep a private receipt of the actual adapter, scripts, test roster, checker, toolchain and tested revisions. Recheck when they change. A code change that adds another private check does not update CI automatically. A local shell replay is not a GitHub Actions run. Require a real hosted run on the intended source before claiming CI coverage.

## Check the failure paths

- In a disposable copy, change the executable to print the correct result but exit nonzero. The build should succeed and the test job should fail. Also test incorrect output, trailing text and an invalid input with the wrong status. Do not rely on [PASS_REGULAR_EXPRESSION](https://cmake.org/cmake/help/latest/prop_test/PASS_REGULAR_EXPRESSION.html): it can accept matching text despite the wrong exit code.
- Remove, rename, skip or disable a required test. Plain CTest can succeed for an empty suite. `--no-tests=error` is necessary here but insufficient: some required tests can be missing or [skipped](https://cmake.org/cmake/help/latest/prop_test/SKIP_RETURN_CODE.html) while CTest still succeeds. The fixture checks the exact three-case JUnit roster and actual run status. An unrelated skipped test in some other project is not automatically a failure.
- Even an exact roster can pass if test commands do nothing. Keep independent behavior checks outside builder control. The factory still requires its sandbox, protected verification and separate release approval. A compiler probe, test name, local invocation or green badge on an unrelated checkout cannot replace these gates.

No third-party action, credentials, online service or new factory dependency is needed for this fixture. It does not qualify generic adapters, cross-compilation, Windows or a live release.
