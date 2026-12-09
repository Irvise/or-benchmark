/*!
* \file   JCRK-OpenRadioss.cxx
* \brief  This file implements the umat interface for the JCRK behaviour law
* \author irvise
* \date 2026
*/

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif /* NOMINMAX */
#include <windows.h>
#ifdef small
#undef small
#endif /* small */
#endif /* _WIN32 */

#ifndef MFRONT_SHAREDOBJ
#define MFRONT_SHAREDOBJ TFEL_VISIBILITY_EXPORT
#endif /* MFRONT_SHAREDOBJ */

#ifndef MFRONT_EXPORT_SYMBOL
#define MFRONT_EXPORT_SYMBOL(TYPE, NAME, VALUE) \
  MFRONT_SHAREDOBJ extern TYPE NAME;            \
  MFRONT_SHAREDOBJ TYPE NAME = VALUE
#endif /* MFRONT_EXPORT_SYMBOL*/

#ifndef MFRONT_EXPORT_ARRAY_ARGUMENTS
#define MFRONT_EXPORT_ARRAY_ARGUMENTS(...) __VA_ARGS__
#endif /* MFRONT_EXPORT_ARRAY_ARGUMENTS */

#ifndef MFRONT_EXPORT_ARRAY_OF_SYMBOLS
#define MFRONT_EXPORT_ARRAY_OF_SYMBOLS(TYPE, NAME, SIZE, VALUE) \
  MFRONT_SHAREDOBJ extern TYPE NAME[SIZE];                      \
  MFRONT_SHAREDOBJ TYPE NAME[SIZE] = {VALUE}
#endif /* MFRONT_EXPORT_ARRAY_OF_SYMBOLS*/

#include<iostream>
#include<cstdlib>
#include"TFEL/Material/OutOfBoundsPolicy.hxx"
#include"TFEL/Math/t2tot2.hxx"
#include"TFEL/Math/t2tost2.hxx"
#include"TFEL/Material/JCRK.hxx"
#include"MFront/GenericBehaviour/GenericBehaviourTraits.hxx"
#include"MFront/GenericBehaviour/Integrate.hxx"
#include"MFront/GenericBehaviour/JCRK-OpenRadioss.hxx"

static tfel::material::OutOfBoundsPolicy&
JCRK_getOutOfBoundsPolicy(){
static auto policy = tfel::material::None;
return policy;
}

namespace mfront::gb{

template<>
struct GenericBehaviourTraits<tfel::material::JCRK<tfel::material::ModellingHypothesis::TRIDIMENSIONAL, real, false>>{
static constexpr auto hypothesis = tfel::material::ModellingHypothesis::TRIDIMENSIONAL;
static constexpr auto N = tfel::material::ModellingHypothesisToSpaceDimension<hypothesis>::value;
static constexpr auto StensorSize = tfel::material::ModellingHypothesisToStensorSize<hypothesis>::value;
static constexpr auto TensorSize = tfel::material::ModellingHypothesisToTensorSize<hypothesis>::value;
};

} // end of namespace mfront::gb

#ifdef __cplusplus
extern "C"{
#endif /* __cplusplus */

MFRONT_EXPORT_SYMBOL(const char*, JCRK_author, "irvise");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_date, "2026");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_description, "Johnson - Cook plasticity integrated with Runge - Kutta .\nThe JC rate factor is evaluated explicitly at the current state\n( no Newton ) , matching the native Radioss LAW2 approach .");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_validator, "");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_build_id, "");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_mfront_ept, "JCRK");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_tfel_version, "5.2.0-dev");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_unit_system, "");

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_mfront_mkt, 1u);

MFRONT_EXPORT_SYMBOL(const char*, JCRK_mfront_interface, "OpenRadioss");

MFRONT_EXPORT_SYMBOL(const char*, JCRK_src, "JCRK.mfront");

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nModellingHypotheses, 1u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, JCRK_ModellingHypotheses, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS("Tridimensional"));

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nMainVariables, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nGradients, 1u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, JCRK_GradientsTypes, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS(1));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, JCRK_Gradients, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS("Strain"));

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nThermodynamicForces, 1u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, JCRK_ThermodynamicForcesTypes, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS(1));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, JCRK_ThermodynamicForces, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS("Stress"));

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nTangentOperatorBlocks, 2u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, JCRK_TangentOperatorBlocks, 2, MFRONT_EXPORT_ARRAY_ARGUMENTS("Stress",
"Strain"));

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_BehaviourType, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_BehaviourKinematic, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_SymmetryType, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_ElasticSymmetryType, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_api_version, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_TemperatureRemovedFromExternalStateVariables, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_UsableInPurelyImplicitResolution, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nMaterialProperties, 2u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, JCRK_MaterialProperties, 2, MFRONT_EXPORT_ARRAY_ARGUMENTS("YoungModulus",
"PoissonRatio"));

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nInternalStateVariables, 3u);
MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, JCRK_InternalStateVariables, 3, MFRONT_EXPORT_ARRAY_ARGUMENTS("ElasticStrain",
"p","evp"));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, JCRK_InternalStateVariablesTypes, 3, MFRONT_EXPORT_ARRAY_ARGUMENTS(1,0,1));

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nExternalStateVariables, 0u);
MFRONT_EXPORT_SYMBOL(const char * const *, JCRK_ExternalStateVariables, nullptr);

MFRONT_EXPORT_SYMBOL(const int *, JCRK_ExternalStateVariablesTypes, nullptr);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nParameters, 8u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, JCRK_Parameters, 8, MFRONT_EXPORT_ARRAY_ARGUMENTS("epsilon",
"ya","yb","yn","jc_c","jc_dp0",
"minimal_time_step_scaling_factor","maximal_time_step_scaling_factor"));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, JCRK_ParametersTypes, 8, MFRONT_EXPORT_ARRAY_ARGUMENTS(0,0,0,0,0,0,0,0));

MFRONT_EXPORT_SYMBOL(double, JCRK_epsilon_ParameterDefaultValue, 1e-10);

MFRONT_EXPORT_SYMBOL(double, JCRK_ya_ParameterDefaultValue, 270);

MFRONT_EXPORT_SYMBOL(double, JCRK_yb_ParameterDefaultValue, 450);

MFRONT_EXPORT_SYMBOL(double, JCRK_yn_ParameterDefaultValue, 0.6);

MFRONT_EXPORT_SYMBOL(double, JCRK_jc_c_ParameterDefaultValue, 0.1);

MFRONT_EXPORT_SYMBOL(double, JCRK_jc_dp0_ParameterDefaultValue, 1);

MFRONT_EXPORT_SYMBOL(double, JCRK_minimal_time_step_scaling_factor_ParameterDefaultValue, 0.1);

MFRONT_EXPORT_SYMBOL(double, JCRK_maximal_time_step_scaling_factor_ParameterDefaultValue, 1.7976931348623e+308);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_requiresStiffnessTensor, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_requiresThermalExpansionCoefficientTensor, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nInitializeFunctions, 0u);

MFRONT_EXPORT_SYMBOL(const char * const *, JCRK_InitializeFunctions, nullptr);


MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_nPostProcessings, 0u);

MFRONT_EXPORT_SYMBOL(const char * const *, JCRK_PostProcessings, nullptr);


MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_ComputesInternalEnergy, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, JCRK_ComputesDissipatedEnergy, 0u);

MFRONT_SHAREDOBJ void
JCRK_setOutOfBoundsPolicy(const int p){
if(p==0){
JCRK_getOutOfBoundsPolicy() = tfel::material::None;
} else if(p==1){
JCRK_getOutOfBoundsPolicy() = tfel::material::Warning;
} else if(p==2){
JCRK_getOutOfBoundsPolicy() = tfel::material::Strict;
} else {
std::cerr << "JCRK_setOutOfBoundsPolicy: invalid argument\n";
}
}

MFRONT_SHAREDOBJ int
JCRK_setParameter(const char *const key,const double value){
using tfel::material::JCRKParametersInitializer;
auto& i = JCRKParametersInitializer::get();
try{
i.set(key,value);
} catch(std::runtime_error& e){
std::cerr << e.what() << std::endl;
return 0;
}
return 1;
}

MFRONT_SHAREDOBJ int JCRK_Tridimensional(mfront_gb_BehaviourData* const d){
using namespace tfel::material;
using real = mfront::gb::real;
constexpr auto h = ModellingHypothesis::TRIDIMENSIONAL;
using Behaviour = JCRK<h,real,false>;
const auto r = mfront::gb::integrate<Behaviour>(*d, Behaviour::STANDARDTANGENTOPERATOR, JCRK_getOutOfBoundsPolicy());
return r;
} // end of JCRK_Tridimensional

#ifdef __cplusplus
}
#endif /* __cplusplus */

