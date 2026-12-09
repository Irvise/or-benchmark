/*!
* \file   CSRK-OpenRadioss.cxx
* \brief  This file implements the umat interface for the CSRK behaviour law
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
#include"TFEL/Material/CSRK.hxx"
#include"MFront/GenericBehaviour/GenericBehaviourTraits.hxx"
#include"MFront/GenericBehaviour/Integrate.hxx"
#include"MFront/GenericBehaviour/CSRK-OpenRadioss.hxx"

static tfel::material::OutOfBoundsPolicy&
CSRK_getOutOfBoundsPolicy(){
static auto policy = tfel::material::None;
return policy;
}

namespace mfront::gb{

template<>
struct GenericBehaviourTraits<tfel::material::CSRK<tfel::material::ModellingHypothesis::TRIDIMENSIONAL, real, false>>{
static constexpr auto hypothesis = tfel::material::ModellingHypothesis::TRIDIMENSIONAL;
static constexpr auto N = tfel::material::ModellingHypothesisToSpaceDimension<hypothesis>::value;
static constexpr auto StensorSize = tfel::material::ModellingHypothesisToStensorSize<hypothesis>::value;
static constexpr auto TensorSize = tfel::material::ModellingHypothesisToTensorSize<hypothesis>::value;
};

} // end of namespace mfront::gb

#ifdef __cplusplus
extern "C"{
#endif /* __cplusplus */

MFRONT_EXPORT_SYMBOL(const char*, CSRK_author, "irvise");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_date, "2026");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_description, "Cowper - Symonds viscoplasticity ( native LAW44 - equivalent , VP = 1 ) :\nvon Mises criterion , tabulated rate - independent hardening ( a + b * p ^ n\nsampled on the geometric grid ) and the Cowper - Symonds overstress\nrate form dpr = cs_c * ( seq / sigy - 1 ) ^ cs_p evaluated explicitly at the\ncurrent state ( no Newton ) . Integrated with RK2 .");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_validator, "");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_build_id, "");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_mfront_ept, "CSRK");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_tfel_version, "5.2.0-dev");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_unit_system, "");

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_mfront_mkt, 1u);

MFRONT_EXPORT_SYMBOL(const char*, CSRK_mfront_interface, "OpenRadioss");

MFRONT_EXPORT_SYMBOL(const char*, CSRK_src, "CSRK.mfront");

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nModellingHypotheses, 1u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, CSRK_ModellingHypotheses, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS("Tridimensional"));

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nMainVariables, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nGradients, 1u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, CSRK_GradientsTypes, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS(1));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, CSRK_Gradients, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS("Strain"));

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nThermodynamicForces, 1u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, CSRK_ThermodynamicForcesTypes, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS(1));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, CSRK_ThermodynamicForces, 1, MFRONT_EXPORT_ARRAY_ARGUMENTS("Stress"));

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nTangentOperatorBlocks, 2u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, CSRK_TangentOperatorBlocks, 2, MFRONT_EXPORT_ARRAY_ARGUMENTS("Stress",
"Strain"));

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_BehaviourType, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_BehaviourKinematic, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_SymmetryType, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_ElasticSymmetryType, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_api_version, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_TemperatureRemovedFromExternalStateVariables, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_UsableInPurelyImplicitResolution, 1u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nMaterialProperties, 2u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, CSRK_MaterialProperties, 2, MFRONT_EXPORT_ARRAY_ARGUMENTS("YoungModulus",
"PoissonRatio"));

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nInternalStateVariables, 3u);
MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, CSRK_InternalStateVariables, 3, MFRONT_EXPORT_ARRAY_ARGUMENTS("ElasticStrain",
"p","evp"));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, CSRK_InternalStateVariablesTypes, 3, MFRONT_EXPORT_ARRAY_ARGUMENTS(1,0,1));

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nExternalStateVariables, 0u);
MFRONT_EXPORT_SYMBOL(const char * const *, CSRK_ExternalStateVariables, nullptr);

MFRONT_EXPORT_SYMBOL(const int *, CSRK_ExternalStateVariablesTypes, nullptr);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nParameters, 8u);

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(const char *, CSRK_Parameters, 8, MFRONT_EXPORT_ARRAY_ARGUMENTS("ya",
"yb","yn","cs_c","cs_p","epsilon",
"minimal_time_step_scaling_factor","maximal_time_step_scaling_factor"));

MFRONT_EXPORT_ARRAY_OF_SYMBOLS(int, CSRK_ParametersTypes, 8, MFRONT_EXPORT_ARRAY_ARGUMENTS(0,0,0,0,0,0,0,0));

MFRONT_EXPORT_SYMBOL(double, CSRK_ya_ParameterDefaultValue, 180);

MFRONT_EXPORT_SYMBOL(double, CSRK_yb_ParameterDefaultValue, 450);

MFRONT_EXPORT_SYMBOL(double, CSRK_yn_ParameterDefaultValue, 0.5);

MFRONT_EXPORT_SYMBOL(double, CSRK_cs_c_ParameterDefaultValue, 400);

MFRONT_EXPORT_SYMBOL(double, CSRK_cs_p_ParameterDefaultValue, 5);

MFRONT_EXPORT_SYMBOL(double, CSRK_epsilon_ParameterDefaultValue, 1e-08);

MFRONT_EXPORT_SYMBOL(double, CSRK_minimal_time_step_scaling_factor_ParameterDefaultValue, 0.1);

MFRONT_EXPORT_SYMBOL(double, CSRK_maximal_time_step_scaling_factor_ParameterDefaultValue, 1.7976931348623e+308);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_requiresStiffnessTensor, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_requiresThermalExpansionCoefficientTensor, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nInitializeFunctions, 0u);

MFRONT_EXPORT_SYMBOL(const char * const *, CSRK_InitializeFunctions, nullptr);


MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_nPostProcessings, 0u);

MFRONT_EXPORT_SYMBOL(const char * const *, CSRK_PostProcessings, nullptr);


MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_ComputesInternalEnergy, 0u);

MFRONT_EXPORT_SYMBOL(unsigned short, CSRK_ComputesDissipatedEnergy, 0u);

MFRONT_SHAREDOBJ void
CSRK_setOutOfBoundsPolicy(const int p){
if(p==0){
CSRK_getOutOfBoundsPolicy() = tfel::material::None;
} else if(p==1){
CSRK_getOutOfBoundsPolicy() = tfel::material::Warning;
} else if(p==2){
CSRK_getOutOfBoundsPolicy() = tfel::material::Strict;
} else {
std::cerr << "CSRK_setOutOfBoundsPolicy: invalid argument\n";
}
}

MFRONT_SHAREDOBJ int
CSRK_setParameter(const char *const key,const double value){
using tfel::material::CSRKParametersInitializer;
auto& i = CSRKParametersInitializer::get();
try{
i.set(key,value);
} catch(std::runtime_error& e){
std::cerr << e.what() << std::endl;
return 0;
}
return 1;
}

MFRONT_SHAREDOBJ int CSRK_Tridimensional(mfront_gb_BehaviourData* const d){
using namespace tfel::material;
using real = mfront::gb::real;
constexpr auto h = ModellingHypothesis::TRIDIMENSIONAL;
using Behaviour = CSRK<h,real,false>;
const auto r = mfront::gb::integrate<Behaviour>(*d, Behaviour::STANDARDTANGENTOPERATOR, CSRK_getOutOfBoundsPolicy());
return r;
} // end of CSRK_Tridimensional

#ifdef __cplusplus
}
#endif /* __cplusplus */

